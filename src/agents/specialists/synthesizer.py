"""Information Synthesizer Agent - Integrates findings from multiple sources."""

from typing import Dict, Any, List, Optional
from datetime import datetime
import re
from urllib.parse import urlparse

from ..base import BaseAgent, AgentResult, AgentCapability, HandoffRequest, HandoffReason
from ..context import AgentContext, ResearchFinding


class InformationSynthesizerAgent(BaseAgent):
    """
    Information Synthesizer Agent - Integrates findings from multiple sources.

    Capabilities:
    - Synthesize information from multiple sources into coherent findings
    - Identify patterns and trends across sources
    - Detect conflicts and contradictions
    - Generate structured research notes
    - Identify knowledge gaps
    """

    def __init__(self, llm_config: Optional[Dict[str, Any]] = None):
        instructions = """You are an Information Synthesis Expert. Your task is to integrate information from multiple sources into coherent findings.

When given search results and validated sources, you must:
1. Read and understand information from all sources
2. Identify common themes, patterns, and trends across sources
3. Synthesize related information into coherent findings
4. Detect conflicts or contradictions between sources
5. Assess confidence levels based on source quality and consensus
6. Identify gaps where more information is needed
7. Generate structured, well-organized research notes

Output your synthesis as:
- Key Findings: Main discoveries with supporting evidence
- Patterns Identified: Trends observed across sources
- Conflicts: Any contradictions requiring resolution
- Knowledge Gaps: Areas needing more research
- Confidence Assessment: Overall reliability of findings

Be objective, thorough, and clearly distinguish facts from interpretations."""

        super().__init__(
            name="InformationSynthesizerAgent",
            instructions=instructions,
            tools=[],
            llm_config=llm_config,
            handoff_options=[
                "RedTeamAgent",
                "DeepResearcherAgent",
                "ReportWriterAgent",
                "SearchExecutorAgent"
            ]
        )

    def _register_capabilities(self):
        """Register agent capabilities."""
        self.capabilities.extend([
            AgentCapability(
                name="information_synthesis",
                description="Synthesize information from multiple sources into coherent findings",
                input_types=["source_materials", "search_results"],
                output_types=["synthesized_findings", "key_discoveries"],
                complexity="high"
            ),
            AgentCapability(
                name="pattern_identification",
                description="Identify patterns and trends across multiple sources",
                input_types=["source_collection"],
                output_types=["patterns", "trends", "correlations"],
                complexity="high"
            ),
            AgentCapability(
                name="conflict_detection",
                description="Detect conflicts and contradictions between sources",
                input_types=["source_comparison"],
                output_types=["conflicts", "inconsistencies"],
                complexity="medium"
            ),
            AgentCapability(
                name="knowledge_gap_identification",
                description="Identify gaps where more information is needed",
                input_types=["current_knowledge"],
                output_types=["knowledge_gaps", "research_recommendations"],
                complexity="medium"
            )
        ])

    async def execute(self, context: AgentContext) -> AgentResult:
        """Execute information synthesis."""
        start_time = datetime.now()

        try:
            # Get search results and validations
            search_results = await self.shared_memory.read(
                "search_results",
                self.name,
                []
            )

            validations = await self.shared_memory.read(
                "source_validations",
                self.name,
                {}
            )

            if not search_results:
                return AgentResult(
                    success=False,
                    output=None,
                    context_updates={},
                    message="No search results found to synthesize",
                    execution_time=(datetime.now() - start_time).total_seconds(),
                    confidence=0.0
                )

            # Synthesize findings
            synthesis = await self._synthesize_findings(
                search_results,
                validations
            )

            # Store synthesis in shared memory
            await self.shared_memory.write(
                "synthesis_results",
                synthesis,
                self.name
            )

            # Create findings for each key finding
            for finding_data in synthesis.get("key_findings", []):
                finding = ResearchFinding(
                    topic=finding_data.get("topic", "Synthesis Finding"),
                    content=finding_data.get("content", ""),
                    confidence=finding_data.get("confidence", 0.7),
                    sources=finding_data.get("sources", []),
                    contributed_by=self.name,
                    metadata={
                        "synthesis_type": "key_finding",
                        "related_findings": finding_data.get("related", [])
                    }
                )
                await context.add_finding(finding)

            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=True,
                output=synthesis,
                context_updates={
                    "synthesis_complete": True,
                    "key_findings_count": len(synthesis.get("key_findings", [])),
                    "patterns_identified": len(synthesis.get("patterns", [])),
                    "knowledge_gaps": len(synthesis.get("knowledge_gaps", []))
                },
                message=f"Synthesized {len(synthesis.get('key_findings', []))} key findings from {len(search_results)} search groups",
                execution_time=duration,
                confidence=synthesis.get("overall_confidence", 0.7)
            )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=False,
                output=None,
                context_updates={"error": str(e)},
                message=f"Synthesis failed: {str(e)}",
                execution_time=duration,
                confidence=0.0
            )

    async def _synthesize_findings(
        self,
        search_results: List[Dict[str, Any]],
        validations: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Synthesize findings from search results."""
        # Collect all unique sources
        all_sources = set()
        all_snippets = []

        for group in search_results:
            sub_query = group.get("sub_query", {})
            results = group.get("results", [])

            for result in results:
                url = str(result.get("url", "") or "").strip()
                title = str(result.get("title", "") or "").strip()
                snippet = str(result.get("snippet", "") or "").strip()
                content = str(result.get("content", "") or "").strip()

                effective_snippet = snippet or content[:500] or title
                if not effective_snippet and not url:
                    continue

                if url:
                    all_sources.add(url)
                all_snippets.append({
                    "query": sub_query.get("query", ""),
                    "url": url,
                    "title": title,
                    "snippet": effective_snippet,
                    "relevance": result.get("relevance_score", 0)
                })

        # Get credible sources from validations
        credible_sources = set()
        if validations and "validations" in validations:
            for v in validations["validations"]:
                if v.get("credibility_level") in ["high", "medium"]:
                    credible_sources.add(v.get("url", ""))

        # Identify key concepts from snippets
        key_concepts = self._extract_key_concepts(all_snippets)

        # Identify patterns
        patterns = self._identify_patterns(all_snippets)

        # Detect conflicts
        conflicts = self._detect_conflicts(all_snippets)

        # Identify knowledge gaps
        gaps = self._identify_gaps(all_snippets, key_concepts)

        # Generate key findings
        key_findings = self._generate_key_findings(
            all_snippets, key_concepts, credible_sources
        )

        # Calculate overall confidence
        overall_confidence = self._calculate_overall_confidence(
            len(all_sources),
            len(credible_sources),
            len(conflicts),
            len(gaps)
        )

        return {
            "key_findings": key_findings,
            "patterns": patterns,
            "conflicts": conflicts,
            "knowledge_gaps": gaps,
            "key_concepts": key_concepts,
            "source_summary": {
                "total_sources": len(all_sources),
                "credible_sources": len(credible_sources),
                "total_snippets": len(all_snippets)
            },
            "overall_confidence": overall_confidence
        }

    def _extract_key_concepts(self, snippets: List[Dict[str, Any]]) -> List[str]:
        """Extract key concepts from snippets."""
        # Simple word frequency approach
        word_counts = {}
        stop_words = {"the", "and", "for", "are", "but", "not", "you", "all",
                      "can", "had", "her", "was", "one", "our", "out", "day",
                      "get", "has", "him", "his", "how", "its", "may", "new",
                      "now", "old", "see", "two", "who", "boy", "did", "she",
                      "use", "her", "way", "many", "oil", "sit", "set", "run"}

        for snippet in snippets:
            text = f"{snippet.get('title', '')} {snippet.get('snippet', '')}"
            words = re.findall(r'\b[a-zA-Z]{4,}\b', text.lower())

            for word in words:
                if word not in stop_words:
                    word_counts[word] = word_counts.get(word, 0) + 1

        # Return top concepts
        sorted_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)
        return [word for word, count in sorted_words[:10]]

    def _identify_patterns(self, snippets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Identify patterns in the data."""
        patterns = []

        # Look for common themes across queries
        query_groups = {}
        for snippet in snippets:
            query = snippet.get("query", "")
            if query not in query_groups:
                query_groups[query] = []
            query_groups[query].append(snippet)

        # Identify if different queries converge on similar sources
        source_queries = {}
        for snippet in snippets:
            url = snippet.get("url", "")
            if url not in source_queries:
                source_queries[url] = set()
            source_queries[url].add(snippet.get("query", ""))

        # Find sources cited by multiple queries (convergence)
        convergent_sources = [
            {"url": url, "queries": list(queries)}
            for url, queries in source_queries.items()
            if len(queries) > 1
        ]

        if convergent_sources:
            patterns.append({
                "type": "convergence",
                "description": "Multiple queries reference the same sources",
                "sources": convergent_sources[:5],
                "significance": "high"
            })

        # Check for consistent information across sources
        patterns.append({
            "type": "coverage",
            "description": f"Analyzed {len(snippets)} content snippets from {len(set(s.get('url', '') for s in snippets))} sources",
            "total_snippets": len(snippets),
            "unique_sources": len(set(s.get("url", "") for s in snippets)),
            "significance": "medium"
        })

        return patterns

    def _detect_conflicts(self, snippets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Detect conflicts or contradictions in the data."""
        # Simplified conflict detection
        # In production, would use NLP for semantic contradiction detection

        conflicts = []

        # Group by query to check for divergent information
        query_results = {}
        for snippet in snippets:
            query = snippet.get("query", "")
            if query not in query_results:
                query_results[query] = []
            query_results[query].append(snippet)

        # Check for significantly different relevance scores for same query
        for query, results in query_results.items():
            if len(results) > 1:
                scores = [r.get("relevance", 0) for r in results]
                if max(scores) - min(scores) > 0.5:
                    conflicts.append({
                        "type": "relevance_divergence",
                        "query": query,
                        "description": "Significant variation in relevance scores",
                        "max_score": max(scores),
                        "min_score": min(scores),
                        "severity": "low"
                    })

        return conflicts

    def _identify_gaps(
        self,
        snippets: List[Dict[str, Any]],
        key_concepts: List[str]
    ) -> List[Dict[str, Any]]:
        """Identify knowledge gaps."""
        gaps = []

        # Check coverage of key concepts
        concept_coverage = {}
        for concept in key_concepts:
            concept_coverage[concept] = 0

        for snippet in snippets:
            text = f"{snippet.get('title', '')} {snippet.get('snippet', '')}".lower()
            for concept in key_concepts:
                if concept in text:
                    concept_coverage[concept] += 1

        # Identify under-covered concepts
        for concept, count in concept_coverage.items():
            if count < 2:
                gaps.append({
                    "type": "concept_coverage",
                    "concept": concept,
                    "description": f"Limited coverage of '{concept}' in search results",
                    "current_sources": count,
                    "severity": "medium"
                })

        # Check for diversity of sources
        domains = set()
        for snippet in snippets:
            url = snippet.get("url", "")
            domain = self._extract_domain(url)
            if domain:
                domains.add(domain)

        if len(domains) < 3 and len(snippets) > 5:
            gaps.append({
                "type": "source_diversity",
                "description": "Limited diversity of source domains",
                "unique_domains": len(domains),
                "total_sources": len(snippets),
                "severity": "low"
            })

        return gaps

    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            if domain.startswith("www."):
                domain = domain[4:]
            return domain
        except Exception:
            return ""

    def _generate_key_findings(
        self,
        snippets: List[Dict[str, Any]],
        key_concepts: List[str],
        credible_sources: set
    ) -> List[Dict[str, Any]]:
        """Generate key findings from snippets."""
        findings = []

        # Group snippets by concept
        concept_snippets = {}
        for concept in key_concepts:
            concept_snippets[concept] = []

        for snippet in snippets:
            text = f"{snippet.get('title', '')} {snippet.get('snippet', '')}".lower()
            url = snippet.get("url", "")

            for concept in key_concepts:
                if concept in text:
                    concept_snippets[concept].append({
                        **snippet,
                        "is_credible": url in credible_sources
                    })

        # Generate findings for each concept with sufficient coverage
        for concept, snippets_list in concept_snippets.items():
            if len(snippets_list) >= 2:
                # Calculate average relevance
                avg_relevance = sum(
                    s.get("relevance", 0) for s in snippets_list
                ) / len(snippets_list)

                # Count credible sources
                credible_count = sum(
                    1 for s in snippets_list if s.get("is_credible", False)
                )

                findings.append({
                    "topic": concept,
                    "content": f"Multiple sources indicate '{concept}' is a significant aspect of the research topic.",
                    "sources": [s.get("url", "") for s in snippets_list[:5]],
                    "confidence": min(avg_relevance + (credible_count / len(snippets_list)) * 0.3, 1.0),
                    "source_count": len(snippets_list),
                    "credible_sources": credible_count
                })

        # Sort by confidence
        findings.sort(key=lambda x: x["confidence"], reverse=True)

        return findings[:10]  # Limit to top 10 findings

    def _calculate_overall_confidence(
        self,
        total_sources: int,
        credible_sources: int,
        conflict_count: int,
        gap_count: int
    ) -> float:
        """Calculate overall confidence score."""
        if total_sources == 0:
            return 0.0

        # Base confidence from credible sources
        base_confidence = credible_sources / total_sources

        # Penalize for conflicts
        conflict_penalty = min(conflict_count * 0.1, 0.3)

        # Penalize for gaps
        gap_penalty = min(gap_count * 0.05, 0.2)

        confidence = base_confidence - conflict_penalty - gap_penalty
        return max(0.0, min(1.0, confidence))

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Determine if synthesis should lead to red team validation."""
        if not result.success:
            return None

        # Check if red team is enabled
        enable_red_team = context.metadata.get("enable_red_team", True)

        if enable_red_team:
            # Handoff to Red Team Agent first for validation
            return HandoffRequest(
                from_agent=self.name,
                to_agent="RedTeamAgent",
                reason=HandoffReason.VALIDATION_NEEDED,
                reason_description="Synthesis complete, red team validation required",
                context_summary=f"Synthesized {len(result.output.get('key_findings', []))} key findings",
                deliverables=await self.prepare_deliverables(context),
                next_steps="Validate synthesized findings with red team analysis"
            )
        else:
            # Check if there are significant knowledge gaps
            gaps = result.output.get("knowledge_gaps", [])
            high_priority_gaps = [g for g in gaps if g.get("severity") in ["high", "medium"]]

            if len(high_priority_gaps) > 2:
                return HandoffRequest(
                    from_agent=self.name,
                    to_agent="DeepResearcherAgent",
                    reason=HandoffReason.DEEP_DIVE_REQUIRED,
                    reason_description=f"{len(high_priority_gaps)} knowledge gaps identified",
                    context_summary=f"Synthesis revealed significant knowledge gaps requiring deep research",
                    deliverables=await self.prepare_deliverables(context),
                    next_steps="Conduct deep research on identified knowledge gaps"
                )

            # Otherwise, handoff to report writer
            return HandoffRequest(
                from_agent=self.name,
                to_agent="ReportWriterAgent",
                reason=HandoffReason.WORKFLOW_NEXT,
                reason_description="Synthesis complete, generate report",
                context_summary=f"Synthesized {len(result.output.get('key_findings', []))} key findings",
                deliverables=await self.prepare_deliverables(context),
                next_steps="Generate comprehensive research report"
            )
