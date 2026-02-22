"""
数据模型定义 - 用于可视化的核心数据结构
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import List, Dict, Any, Optional
from uuid import uuid4


class NodeType(Enum):
    """图节点类型"""
    AGENT = auto()
    QUERY = auto()
    SUBQUERY = auto()
    SEARCH = auto()
    SOURCE = auto()
    FINDING = auto()
    SYNTHESIS = auto()
    REPORT = auto()


class EdgeType(Enum):
    """图边类型"""
    HANDOFF = auto()
    DECOMPOSES = auto()
    SEARCHES = auto()
    REFERENCES = auto()
    SYNTHESIZES = auto()
    GENERATES = auto()


@dataclass
class GraphNode:
    """研究路径图的节点"""
    label: str
    node_type: NodeType
    id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    confidence: Optional[float] = None
    description: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "type": self.node_type.name.lower(),
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
            "confidence": self.confidence,
            "description": self.description
        }


@dataclass
class GraphEdge:
    """研究路径图的边"""
    source: str  # 源节点ID
    target: str  # 目标节点ID
    edge_type: EdgeType
    id: str = field(default_factory=lambda: str(uuid4()))
    label: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "target": self.target,
            "type": self.edge_type.name.lower(),
            "label": self.label,
            "metadata": self.metadata
        }


@dataclass
class ResearchPathGraph:
    """完整的研究路径图容器"""
    nodes: List[GraphNode] = field(default_factory=list)
    edges: List[GraphEdge] = field(default_factory=list)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    query: Optional[str] = None

    def add_node(self, node: GraphNode) -> str:
        self.nodes.append(node)
        return node.id

    def add_edge(self, edge: GraphEdge) -> str:
        self.edges.append(edge)
        return edge.id

    def get_node_by_id(self, node_id: str) -> Optional[GraphNode]:
        for node in self.nodes:
            if node.id == node_id:
                return node
        return None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "query": self.query
        }


class ThoughtType(Enum):
    """思维步骤类型"""
    ANALYSIS = auto()
    DECISION = auto()
    OBSERVATION = auto()
    REASONING = auto()
    CONCLUSION = auto()


@dataclass
class ThoughtStep:
    """思维链中的单个步骤"""
    step_number: int
    thought_type: ThoughtType
    agent_name: str
    content: str
    id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = field(default_factory=datetime.now)
    reasoning: Optional[str] = None
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "step_number": self.step_number,
            "thought_type": self.thought_type.name.lower(),
            "agent_name": self.agent_name,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "reasoning": self.reasoning,
            "input_data": self.input_data,
            "output_data": self.output_data,
            "metadata": self.metadata
        }


@dataclass
class ChainOfThought:
    """完整的思维链容器"""
    steps: List[ThoughtStep] = field(default_factory=list)
    agent_chains: Dict[str, List[ThoughtStep]] = field(default_factory=dict)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

    def add_step(self, step: ThoughtStep) -> None:
        self.steps.append(step)
        if step.agent_name not in self.agent_chains:
            self.agent_chains[step.agent_name] = []
        self.agent_chains[step.agent_name].append(step)

    def get_steps_by_agent(self, agent_name: str) -> List[ThoughtStep]:
        return self.agent_chains.get(agent_name, [])

    def sort_steps(self) -> None:
        self.steps.sort(key=lambda s: s.timestamp)
        for agent in self.agent_chains:
            self.agent_chains[agent].sort(key=lambda s: s.timestamp)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "steps": [s.to_dict() for s in self.steps],
            "agent_chains": {k: [s.to_dict() for s in v] for k, v in self.agent_chains.items()},
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None
        }


@dataclass
class SourceValidation:
    """来源验证数据"""
    source_url: str
    source_title: str
    credibility_score: float  # 0.0 - 1.0
    id: str = field(default_factory=lambda: str(uuid4()))
    domain_authority: Optional[float] = None
    publication_date: Optional[datetime] = None
    author_info: Optional[str] = None
    fact_check_status: Optional[str] = None
    cross_references: int = 0
    validation_notes: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "source_url": self.source_url,
            "source_title": self.source_title,
            "credibility_score": self.credibility_score,
            "domain_authority": self.domain_authority,
            "publication_date": self.publication_date.isoformat() if self.publication_date else None,
            "author_info": self.author_info,
            "fact_check_status": self.fact_check_status,
            "cross_references": self.cross_references,
            "validation_notes": self.validation_notes,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class FindingConfidence:
    """研究发现的置信度数据"""
    finding_statement: str
    confidence_score: float  # 0.0 - 1.0
    id: str = field(default_factory=lambda: str(uuid4()))
    supporting_sources: List[str] = field(default_factory=list)
    contradicting_sources: List[str] = field(default_factory=list)
    validation_count: int = 0
    cross_validation_score: Optional[float] = None
    sentiment: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "finding_statement": self.finding_statement,
            "confidence_score": self.confidence_score,
            "supporting_sources": self.supporting_sources,
            "contradicting_sources": self.contradicting_sources,
            "validation_count": self.validation_count,
            "cross_validation_score": self.cross_validation_score,
            "sentiment": self.sentiment,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class VisualizationData:
    """完整的可视化数据容器"""
    research_path: ResearchPathGraph = field(default_factory=ResearchPathGraph)
    chain_of_thought: ChainOfThought = field(default_factory=ChainOfThought)
    source_validations: List[SourceValidation] = field(default_factory=list)
    finding_confidences: List[FindingConfidence] = field(default_factory=list)
    session_id: Optional[str] = None
    query: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)

    def add_source_validation(self, validation: SourceValidation) -> None:
        self.source_validations.append(validation)

    def add_finding_confidence(self, confidence: FindingConfidence) -> None:
        self.finding_confidences.append(confidence)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "research_path": self.research_path.to_dict(),
            "chain_of_thought": self.chain_of_thought.to_dict(),
            "source_validations": [v.to_dict() for v in self.source_validations],
            "finding_confidences": [c.to_dict() for c in self.finding_confidences],
            "session_id": self.session_id,
            "query": self.query,
            "created_at": self.created_at.isoformat()
        }
