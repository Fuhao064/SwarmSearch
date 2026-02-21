"""Query decomposition node for SwarmSearch."""

from typing import List
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from ..models.state import SubQuery, ResearchState, ResearchConfig


class QueryDecomposer:
    """Decomposes complex queries into sub-queries."""

    def __init__(self, config: ResearchConfig):
        self.config = config
        self.llm = ChatOpenAI(
            model=config.llm_model,
            temperature=config.temperature,
            api_key=config.openai_api_key,
            base_url=config.openai_api_base,
        )

    async def decompose(self, state: ResearchState) -> ResearchState:
        """
        Decompose the original query into sub-queries.

        Args:
            state: Current research state

        Returns:
            Updated state with sub-queries
        """
        # 如果已经分解过且没有新的gaps需要处理，直接返回
        if state.sub_queries and not state.metadata.get("has_gaps", False):
            # 确保 active_queries 被清空，因为所有查询都已处理
            state.active_queries = []
            return state

        # 第一次迭代或需要深度探索
        if state.iteration == 0 and not state.sub_queries:
            # 初始分解
            state = await self._initial_decompose(state)
        else:
            # 深度探索 - 从 gaps 创建子查询
            state = await self._deep_dive_decompose(state)

        return state

    async def _initial_decompose(self, state: ResearchState) -> ResearchState:
        """执行初始查询分解。"""
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a research assistant specializing in breaking down complex queries into manageable sub-queries.
Your task is to analyze the given research question and decompose it into {max_subqueries} focused sub-queries.

Guidelines:
1. Each sub-query should address a specific aspect of the main query
2. Sub-queries should be specific and actionable for search
3. Prioritize sub-queries based on importance
4. Ensure sub-queries cover different aspects of the main query

Output format: Return ONLY a JSON array of objects with 'query', 'purpose', and 'priority' fields."""),
            ("human", "Research query: {query}")
        ])

        chain = prompt | self.llm

        try:
            response = await chain.ainvoke({
                "query": state.original_query,
                "max_subqueries": self.config.max_subqueries
            })

            # Parse the response to extract sub-queries
            import json
            content = response.content

            # Try to extract JSON from the response
            try:
                # Find JSON array in the response
                start_idx = content.find('[')
                end_idx = content.rfind(']') + 1
                if start_idx != -1 and end_idx > start_idx:
                    json_str = content[start_idx:end_idx]
                    sub_queries_data = json.loads(json_str)
                else:
                    sub_queries_data = json.loads(content)
            except json.JSONDecodeError:
                # Fallback: create a single sub-query
                sub_queries_data = [{
                    "query": state.original_query,
                    "purpose": "Main research query",
                    "priority": 1
                }]

            # Create SubQuery objects
            sub_queries = []
            for sq_data in sub_queries_data[:self.config.max_subqueries]:
                sub_query = SubQuery(
                    query=sq_data.get("query", ""),
                    purpose=sq_data.get("purpose", ""),
                    priority=sq_data.get("priority", 1),
                    depth=0
                )
                sub_queries.append(sub_query)

            state.sub_queries = sub_queries
            state.active_queries = sub_queries.copy()

        except Exception as e:
            print(f"Error decomposing query: {e}")
            # Fallback: use original query as single sub-query
            state.sub_queries = [SubQuery(
                query=state.original_query,
                purpose="Main research query",
                priority=1,
                depth=0
            )]
            state.active_queries = state.sub_queries.copy()

        return state

    async def _deep_dive_decompose(self, state: ResearchState) -> ResearchState:
        """执行深度探索分解（从gaps创建子查询）。"""
        from ..nodes.evaluator import Evaluator
        evaluator = Evaluator(self.config)
        gaps = evaluator.identify_gaps(state)

        if gaps:
            print(f"Identified {len(gaps)} gaps for deep dive...")
            state.sub_queries.extend(gaps)
            state.active_queries = gaps
            state.metadata["has_gaps"] = True
        else:
            print("No significant gaps identified.")
            state.active_queries = []
            state.metadata["has_gaps"] = False

        return state

    async def handle_recursive_decomposition(self, state: ResearchState) -> ResearchState:
        """处理递归分解的包装方法。"""
        return await self._deep_dive_decompose(state)
