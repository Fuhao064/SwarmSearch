"""
执行追踪器 - 监听系统事件并收集可视化数据
"""
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, Optional, Callable

from .data_models import (
    VisualizationData,
    ResearchPathGraph,
    ChainOfThought,
    GraphNode,
    GraphEdge,
    ThoughtStep,
    SourceValidation,
    FindingConfidence,
    NodeType,
    EdgeType,
    ThoughtType
)

logger = logging.getLogger(__name__)


class ExecutionTracer:
    """
    执行追踪器 - 通过 progress_callback 机制收集事件

    用法：
        tracer = ExecutionTracer()
        swarm = SwarmResearch(progress_callback=tracer.handle_event)
        results = await swarm.research(query, enable_visualization=True)
        visualization_data = tracer.get_data()
    """

    def __init__(self, session_id: Optional[str] = None):
        self.session_id = session_id or f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.data = VisualizationData(session_id=self.session_id)
        self.agent_node_ids: Dict[str, str] = {}  # agent_name -> node_id
        self.current_agent_node: Optional[str] = None
        self.step_counter = 0
        self._lock = asyncio.Lock()
        self._event_handlers: Dict[str, Callable] = self._register_event_handlers()

    def _register_event_handlers(self) -> Dict[str, Callable]:
        """注册事件处理器映射"""
        return {
            "session_started": self._handle_session_started,
            "session_completed": self._handle_session_completed,
            "session_failed": self._handle_session_failed,
            "agent_started": self._handle_agent_started,
            "agent_completed": self._handle_agent_completed,
            "specialist_started": self._handle_specialist_started,
            "specialist_completed": self._handle_specialist_completed,
            "specialist_timeout": self._handle_specialist_timeout,
            "search_subquery_started": self._handle_search_subquery_started,
            "search_subquery_completed": self._handle_search_subquery_completed,
            "deep_research_started": self._handle_deep_research_started,
            "deep_research_gap_started": self._handle_deep_research_gap_started,
            "source_validation": self._handle_source_validation,
            "finding_created": self._handle_finding_created,
            "thought": self._handle_thought,
        }

    def _normalize_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normalize incoming progress events to tracer schema.

        Accepts both:
        - {"type": "...", "timestamp": "...", "data": {...}}
        - {"event": "...", "timestamp": "...", ...flat payload...}
        """
        event_type = event.get("type") or event.get("event") or "unknown"
        timestamp = event.get("timestamp") or datetime.now().isoformat()

        if isinstance(event.get("data"), dict):
            data = dict(event.get("data") or {})
        else:
            data = {
                k: v for k, v in event.items()
                if k not in {"type", "event", "timestamp"}
            }

        # Compat mapping for current progress payloads.
        if "agent" in data and "agent_name" not in data:
            data["agent_name"] = data["agent"]
        if "specialist" in data and "agent_name" not in data:
            data["agent_name"] = data["specialist"]
        if "query" in data and "subquery" not in data and event_type.startswith("search_subquery"):
            data["subquery"] = data["query"]
        if "result_count" in data and "results_count" not in data:
            data["results_count"] = data["result_count"]
        if "gap_topic" in data and "gap" not in data:
            data["gap"] = data["gap_topic"]

        return {
            "type": event_type,
            "timestamp": timestamp,
            "data": data,
        }

    async def handle_event(self, event: Dict[str, Any]) -> None:
        """
        主事件处理入口 - 从 progress_callback 接收事件

        Args:
            event: 事件字典，格式: {
                "type": "event_name",
                "timestamp": "ISO-8601 datetime",
                "data": {...}
            }
        """
        normalized_event = self._normalize_event(event)
        event_type = normalized_event.get("type", "unknown")

        async with self._lock:
            handler = self._event_handlers.get(event_type)
            if handler:
                try:
                    await handler(normalized_event)
                except Exception as e:
                    logger.warning(f"Error handling event {event_type}: {e}")
            else:
                await self._handle_unknown_event(normalized_event)

    async def _handle_session_started(self, event: Dict[str, Any]) -> None:
        """处理会话开始事件"""
        data = event.get("data", {})
        query = data.get("query", "")

        self.data.query = query
        self.data.research_path.query = query
        self.data.research_path.start_time = datetime.fromisoformat(event["timestamp"])
        self.data.chain_of_thought.start_time = datetime.fromisoformat(event["timestamp"])

        # 创建起始节点
        node = GraphNode(
            label=f"研究开始: {query[:50]}..." if len(query) > 50 else f"研究开始: {query}",
            node_type=NodeType.QUERY,
            timestamp=datetime.fromisoformat(event["timestamp"]),
            description=query,
            metadata={"event": "session_started"}
        )
        self.current_agent_node = self.data.research_path.add_node(node)

    async def _handle_session_completed(self, event: Dict[str, Any]) -> None:
        """处理会话完成事件"""
        end_time = datetime.fromisoformat(event["timestamp"])
        self.data.research_path.end_time = end_time
        self.data.chain_of_thought.end_time = end_time

        # 创建结束节点
        node = GraphNode(
            label="研究完成",
            node_type=NodeType.REPORT,
            timestamp=end_time,
            metadata={"event": "session_completed"}
        )
        end_node_id = self.data.research_path.add_node(node)

        if self.current_agent_node:
            edge = GraphEdge(
                source=self.current_agent_node,
                target=end_node_id,
                edge_type=EdgeType.GENERATES,
                label="生成报告"
            )
            self.data.research_path.add_edge(edge)

    async def _handle_session_failed(self, event: Dict[str, Any]) -> None:
        """处理会话失败事件"""
        end_time = datetime.fromisoformat(event["timestamp"])
        self.data.research_path.end_time = end_time
        self.data.chain_of_thought.end_time = end_time

        data = event.get("data", {})
        error = data.get("error", "Unknown error")

        node = GraphNode(
            label=f"研究失败: {error[:30]}...",
            node_type=NodeType.REPORT,
            timestamp=end_time,
            description=error,
            metadata={"event": "session_failed", "error": error}
        )
        fail_node_id = self.data.research_path.add_node(node)

        if self.current_agent_node:
            edge = GraphEdge(
                source=self.current_agent_node,
                target=fail_node_id,
                edge_type=EdgeType.GENERATES,
                label="失败"
            )
            self.data.research_path.add_edge(edge)

    async def _handle_agent_started(self, event: Dict[str, Any]) -> None:
        """处理代理开始事件"""
        data = event.get("data", {})
        agent_name = data.get("agent_name", "UnknownAgent")
        timestamp = datetime.fromisoformat(event["timestamp"])

        node = GraphNode(
            label=agent_name,
            node_type=NodeType.AGENT,
            timestamp=timestamp,
            metadata={"event": "agent_started", "agent_name": agent_name}
        )
        agent_node_id = self.data.research_path.add_node(node)
        self.agent_node_ids[agent_name] = agent_node_id

        if self.current_agent_node:
            edge = GraphEdge(
                source=self.current_agent_node,
                target=agent_node_id,
                edge_type=EdgeType.HANDOFF,
                label="移交"
            )
            self.data.research_path.add_edge(edge)

        self.current_agent_node = agent_node_id

        # 添加思维步骤
        self.step_counter += 1
        thought = ThoughtStep(
            step_number=self.step_counter,
            thought_type=ThoughtType.OBSERVATION,
            agent_name=agent_name,
            content=f"{agent_name} 开始执行",
            timestamp=timestamp
        )
        self.data.chain_of_thought.add_step(thought)

    async def _handle_agent_completed(self, event: Dict[str, Any]) -> None:
        """处理代理完成事件"""
        data = event.get("data", {})
        agent_name = data.get("agent_name", "UnknownAgent")
        timestamp = datetime.fromisoformat(event["timestamp"])

        self.step_counter += 1
        thought = ThoughtStep(
            step_number=self.step_counter,
            thought_type=ThoughtType.CONCLUSION,
            agent_name=agent_name,
            content=f"{agent_name} 执行完成",
            timestamp=timestamp
        )
        self.data.chain_of_thought.add_step(thought)

    async def _handle_specialist_started(self, event: Dict[str, Any]) -> None:
        """处理专家代理开始事件"""
        await self._handle_agent_started(event)

    async def _handle_specialist_completed(self, event: Dict[str, Any]) -> None:
        """处理专家代理完成事件"""
        await self._handle_agent_completed(event)

    async def _handle_specialist_timeout(self, event: Dict[str, Any]) -> None:
        """处理专家代理超时事件"""
        data = event.get("data", {})
        agent_name = data.get("agent_name", "UnknownAgent")
        timestamp = datetime.fromisoformat(event["timestamp"])

        self.step_counter += 1
        thought = ThoughtStep(
            step_number=self.step_counter,
            thought_type=ThoughtType.OBSERVATION,
            agent_name=agent_name,
            content=f"{agent_name} 执行超时",
            timestamp=timestamp,
            metadata={"timeout": True}
        )
        self.data.chain_of_thought.add_step(thought)

    async def _handle_search_subquery_started(self, event: Dict[str, Any]) -> None:
        """处理搜索子查询开始事件"""
        data = event.get("data", {})
        subquery = data.get("subquery", "")
        timestamp = datetime.fromisoformat(event["timestamp"])

        node = GraphNode(
            label=f"搜索: {subquery[:40]}..." if len(subquery) > 40 else f"搜索: {subquery}",
            node_type=NodeType.SUBQUERY,
            timestamp=timestamp,
            description=subquery,
            metadata={"event": "search_subquery_started", "subquery": subquery}
        )
        search_node_id = self.data.research_path.add_node(node)

        if self.current_agent_node:
            edge = GraphEdge(
                source=self.current_agent_node,
                target=search_node_id,
                edge_type=EdgeType.SEARCHES,
                label="搜索"
            )
            self.data.research_path.add_edge(edge)

        self.step_counter += 1
        thought = ThoughtStep(
            step_number=self.step_counter,
            thought_type=ThoughtType.ANALYSIS,
            agent_name=data.get("agent_name", "SearchExecutor"),
            content=f"执行搜索: {subquery}",
            timestamp=timestamp,
            input_data={"subquery": subquery}
        )
        self.data.chain_of_thought.add_step(thought)

    async def _handle_search_subquery_completed(self, event: Dict[str, Any]) -> None:
        """处理搜索子查询完成事件"""
        data = event.get("data", {})
        subquery = data.get("subquery", "")
        results_count = data.get("results_count", 0)
        timestamp = datetime.fromisoformat(event["timestamp"])

        # 创建来源节点
        for i in range(min(results_count, 5)):  # 最多显示5个来源
            result = data.get("results", [{}])[i] if i < len(data.get("results", [])) else {}
            title = result.get("title", f"Result {i+1}")
            url = result.get("url", "")

            source_node = GraphNode(
                label=title[:30] + "..." if len(title) > 30 else title,
                node_type=NodeType.SOURCE,
                timestamp=timestamp,
                description=url,
                metadata={"title": title, "url": url}
            )
            source_node_id = self.data.research_path.add_node(source_node)

            if self.current_agent_node:
                edge = GraphEdge(
                    source=self.current_agent_node,
                    target=source_node_id,
                    edge_type=EdgeType.REFERENCES,
                    label="引用"
                )
                self.data.research_path.add_edge(edge)

        self.step_counter += 1
        thought = ThoughtStep(
            step_number=self.step_counter,
            thought_type=ThoughtType.OBSERVATION,
            agent_name=data.get("agent_name", "SearchExecutor"),
            content=f"搜索完成，找到 {results_count} 个结果",
            timestamp=timestamp,
            output_data={"results_count": results_count}
        )
        self.data.chain_of_thought.add_step(thought)

    async def _handle_deep_research_started(self, event: Dict[str, Any]) -> None:
        """处理深度研究开始事件"""
        data = event.get("data", {})
        topic = data.get("topic", "")
        timestamp = datetime.fromisoformat(event["timestamp"])

        node = GraphNode(
            label=f"深度研究: {topic[:30]}...",
            node_type=NodeType.FINDING,
            timestamp=timestamp,
            description=topic,
            metadata={"event": "deep_research_started"}
        )
        dr_node_id = self.data.research_path.add_node(node)

        if self.current_agent_node:
            edge = GraphEdge(
                source=self.current_agent_node,
                target=dr_node_id,
                edge_type=EdgeType.SYNTHESIZES,
                label="深度研究"
            )
            self.data.research_path.add_edge(edge)

        self.step_counter += 1
        thought = ThoughtStep(
            step_number=self.step_counter,
            thought_type=ThoughtType.REASONING,
            agent_name="DeepResearcher",
            content=f"开始深度研究: {topic}",
            timestamp=timestamp
        )
        self.data.chain_of_thought.add_step(thought)

    async def _handle_deep_research_gap_started(self, event: Dict[str, Any]) -> None:
        """处理深度研究缺口分析事件"""
        data = event.get("data", {})
        gap = data.get("gap", "")
        timestamp = datetime.fromisoformat(event["timestamp"])

        self.step_counter += 1
        thought = ThoughtStep(
            step_number=self.step_counter,
            thought_type=ThoughtType.ANALYSIS,
            agent_name="DeepResearcher",
            content=f"识别研究缺口: {gap}",
            timestamp=timestamp
        )
        self.data.chain_of_thought.add_step(thought)

    async def _handle_source_validation(self, event: Dict[str, Any]) -> None:
        """处理来源验证事件"""
        data = event.get("data", {})
        timestamp = datetime.fromisoformat(event["timestamp"])

        validation = SourceValidation(
            source_url=data.get("url", ""),
            source_title=data.get("title", ""),
            credibility_score=data.get("credibility_score", 0.5),
            domain_authority=data.get("domain_authority"),
            publication_date=datetime.fromisoformat(data["publication_date"]) if data.get("publication_date") else None,
            author_info=data.get("author_info"),
            fact_check_status=data.get("fact_check_status"),
            cross_references=data.get("cross_references", 0),
            validation_notes=data.get("validation_notes"),
            timestamp=timestamp
        )
        self.data.add_source_validation(validation)

        # 更新对应来源节点的置信度
        for node in self.data.research_path.nodes:
            if node.node_type == NodeType.SOURCE:
                if node.metadata.get("url") == validation.source_url:
                    node.confidence = validation.credibility_score
                    break

        self.step_counter += 1
        thought = ThoughtStep(
            step_number=self.step_counter,
            thought_type=ThoughtType.ANALYSIS,
            agent_name=data.get("agent_name", "SourceValidator"),
            content=f"验证来源: {validation.source_title} (置信度: {validation.credibility_score:.2f})",
            timestamp=timestamp
        )
        self.data.chain_of_thought.add_step(thought)

    async def _handle_finding_created(self, event: Dict[str, Any]) -> None:
        """处理研究发现创建事件"""
        data = event.get("data", {})
        timestamp = datetime.fromisoformat(event["timestamp"])

        finding = FindingConfidence(
            finding_statement=data.get("statement", ""),
            confidence_score=data.get("confidence_score", 0.5),
            supporting_sources=data.get("supporting_sources", []),
            contradicting_sources=data.get("contradicting_sources", []),
            validation_count=data.get("validation_count", 0),
            cross_validation_score=data.get("cross_validation_score"),
            sentiment=data.get("sentiment"),
            timestamp=timestamp
        )
        self.data.add_finding_confidence(finding)

        # 创建发现节点
        node = GraphNode(
            label=finding.finding_statement[:40] + "..." if len(finding.finding_statement) > 40 else finding.finding_statement,
            node_type=NodeType.FINDING,
            timestamp=timestamp,
            confidence=finding.confidence_score,
            description=finding.finding_statement,
            metadata={"event": "finding_created"}
        )
        finding_node_id = self.data.research_path.add_node(node)

        if self.current_agent_node:
            edge = GraphEdge(
                source=self.current_agent_node,
                target=finding_node_id,
                edge_type=EdgeType.SYNTHESIZES,
                label=f"发现 (置信度: {finding.confidence_score:.2f})"
            )
            self.data.research_path.add_edge(edge)

        self.step_counter += 1
        thought = ThoughtStep(
            step_number=self.step_counter,
            thought_type=ThoughtType.CONCLUSION,
            agent_name=data.get("agent_name", "Synthesizer"),
            content=f"形成发现: {finding.finding_statement}",
            timestamp=timestamp,
            output_data={"confidence": finding.confidence_score}
        )
        self.data.chain_of_thought.add_step(thought)

    async def _handle_thought(self, event: Dict[str, Any]) -> None:
        """处理通用思维事件"""
        data = event.get("data", {})
        timestamp = datetime.fromisoformat(event["timestamp"])

        thought_type_str = data.get("thought_type", "observation").upper()
        try:
            thought_type = ThoughtType[thought_type_str]
        except KeyError:
            thought_type = ThoughtType.OBSERVATION

        self.step_counter += 1
        thought = ThoughtStep(
            step_number=self.step_counter,
            thought_type=thought_type,
            agent_name=data.get("agent_name", "Unknown"),
            content=data.get("content", ""),
            timestamp=timestamp,
            reasoning=data.get("reasoning"),
            input_data=data.get("input_data"),
            output_data=data.get("output_data")
        )
        self.data.chain_of_thought.add_step(thought)

    async def _handle_unknown_event(self, event: Dict[str, Any]) -> None:
        """处理未知事件"""
        # 记录但不做处理
        pass

    def get_data(self) -> VisualizationData:
        """获取收集的可视化数据"""
        self.data.chain_of_thought.sort_steps()
        return self.data

    def get_data_dict(self) -> Dict[str, Any]:
        """获取字典格式的可视化数据"""
        return self.get_data().to_dict()

    def reset(self) -> None:
        """重置追踪器"""
        self.data = VisualizationData(session_id=self.session_id)
        self.agent_node_ids = {}
        self.current_agent_node = None
        self.step_counter = 0
