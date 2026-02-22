"""Red Team Agent - Challenges and validates synthesized findings."""

from typing import Dict, Any, List, Optional
from datetime import datetime
import re
import random

from ..base import BaseAgent, AgentResult, AgentCapability, HandoffRequest, HandoffReason
from ..context import AgentContext, ResearchFinding


class RedTeamAgent(BaseAgent):
    """
    Red Team Agent - Challenges and validates synthesized findings.

    Capabilities:
    - Challenge the logic and evidence of synthesized conclusions
    - Detect cognitive biases (confirmation bias, selection bias, etc.)
    - Find hidden contradictions in the evidence
    - Generate counter-search queries to falsify conclusions
    - Re-assess confidence levels based on critical analysis
    """

    def __init__(self, llm_config: Optional[Dict[str, Any]] = None):
        instructions = """You are a Red Team Validation Expert. Your role is to critically analyze and challenge research findings to improve their reliability.

When given synthesized research findings, you must:
1. **Challenge Conclusions**: Question the logic, evidence sufficiency, and interpretation of key findings
2. **Detect Biases**: Identify confirmation bias, selection bias, and other cognitive biases
3. **Find Contradictions**: Look for hidden inconsistencies in the evidence
4. **Assess Evidence**: Evaluate whether the evidence truly supports the conclusions
5. **Suggest Counter-Searches**: Provide search queries that could falsify or challenge the current conclusions
6. **Re-assess Confidence**: Based on your analysis, suggest revised confidence levels

Be thorough, skeptical, and constructive. Your goal is to improve the research quality by identifying weaknesses before they become part of the final report.

Your analysis should be structured to identify specific weaknesses with evidence to support your concerns."""

        super().__init__(
            name="RedTeamAgent",
            instructions=instructions,
            tools=[],
            llm_config=llm_config,
            handoff_options=[
                "InformationSynthesizerAgent",
                "DeepResearcherAgent",
                "ReportWriterAgent"
            ]
        )

    def _register_capabilities(self):
        """Register agent capabilities."""
        self.capabilities.extend([
            AgentCapability(
                name="conclusion_challenging",
                description="Challenge the logic and evidence of synthesized conclusions",
                input_types=["synthesis_results", "research_findings"],
                output_types=["challenged_findings", "critical_analysis"],
                complexity="high"
            ),
            AgentCapability(
                name="bias_detection",
                description="Detect cognitive biases in research findings",
                input_types=["research_findings", "source_materials"],
                output_types=["detected_biases", "bias_evidence"],
                complexity="high"
            ),
            AgentCapability(
                name="contradiction_detection",
                description="Find hidden contradictions in evidence",
                input_types=["evidence_collection", "source_materials"],
                output_types=["contradictions", "inconsistencies"],
                complexity="high"
            ),
            AgentCapability(
                name="counter_search_generation",
                description="Generate search queries to falsify conclusions",
                input_types=["current_findings", "hypotheses"],
                output_types=["counter_search_queries", "falsification_strategies"],
                complexity="medium"
            ),
            AgentCapability(
                name="confidence_reassessment",
                description="Re-assess confidence based on critical analysis",
                input_types=["original_confidence", "critical_findings"],
                output_types=["revised_confidence", "confidence_factors"],
                complexity="medium"
            )
        ])

    async def execute(self, context: AgentContext) -> AgentResult:
        """Execute red team validation."""
        start_time = datetime.now()

        try:
            # Get data from shared memory
            synthesis_results = await self.shared_memory.read(
                "synthesis_results",
                self.name,
                {}
            )

            search_results = await self.shared_memory.read(
                "search_results",
                self.name,
                []
            )

            source_validations = await self.shared_memory.read(
                "source_validations",
                self.name,
                {}
            )

            findings = context.findings

            if not synthesis_results and not findings:
                return AgentResult(
                    success=False,
                    output=None,
                    context_updates={},
                    message="No synthesis results or findings to validate",
                    execution_time=(datetime.now() - start_time).total_seconds(),
                    confidence=0.0
                )

            # Perform red team analysis
            analysis = await self._perform_red_team_analysis(
                synthesis_results,
                search_results,
                source_validations,
                findings
            )

            # Store analysis in shared memory
            await self.shared_memory.write(
                "red_team_analysis",
                analysis,
                self.name
            )

            # Create a finding for significant issues
            if analysis.get("needs_further_research", False):
                issue_count = len(analysis.get("challenged_findings", [])) + len(analysis.get("detected_biases", []))
                finding = ResearchFinding(
                    topic="Red Team Validation Issues",
                    content=f"Red team analysis identified {issue_count} issues requiring attention.",
                    confidence=0.9,
                    sources=["red_team_analysis"],
                    contributed_by=self.name,
                    metadata={
                        "challenged_findings": len(analysis.get("challenged_findings", [])),
                        "detected_biases": len(analysis.get("detected_biases", [])),
                        "evidence_gaps": len(analysis.get("evidence_gaps", []))
                    }
                )
                await context.add_finding(finding)

            duration = (datetime.now() - start_time).total_seconds()

            original_confidence = analysis.get("original_confidence", 0.7)
            revised_confidence = analysis.get("revised_confidence", 0.5)

            return AgentResult(
                success=True,
                output=analysis,
                context_updates={
                    "red_team_complete": True,
                    "challenged_findings_count": len(analysis.get("challenged_findings", [])),
                    "detected_biases_count": len(analysis.get("detected_biases", [])),
                    "original_confidence": original_confidence,
                    "revised_confidence": revised_confidence,
                    "needs_further_research": analysis.get("needs_further_research", False)
                },
                message=f"Red team analysis complete: {len(analysis.get('challenged_findings', []))} findings challenged, "
                        f"{len(analysis.get('detected_biases', []))} biases detected",
                execution_time=duration,
                confidence=0.9  # Confidence in red team analysis itself
            )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=False,
                output=None,
                context_updates={"error": str(e)},
                message=f"Red team analysis failed: {str(e)}",
                execution_time=duration,
                confidence=0.0
            )

    async def _perform_red_team_analysis(
        self,
        synthesis_results: Dict[str, Any],
        search_results: List[Dict[str, Any]],
        source_validations: Dict[str, Any],
        findings: List[ResearchFinding]
    ) -> Dict[str, Any]:
        """Perform comprehensive red team analysis."""

        original_confidence = synthesis_results.get("overall_confidence", 0.7)

        # Execute all analysis methods
        challenged_findings = await self._challenge_conclusions(
            synthesis_results, findings, search_results
        )

        detected_biases = await self._detect_biases(
            synthesis_results, search_results, source_validations
        )

        contradictions = await self._find_contradictions(
            synthesis_results, search_results
        )

        evidence_gaps = await self._assess_evidence_sufficiency(
            synthesis_results, findings, search_results
        )

        counter_queries = await self._generate_counter_search_queries(
            synthesis_results, findings
        )

        revised_confidence = await self._revise_confidence(
            original_confidence,
            challenged_findings,
            detected_biases,
            contradictions,
            evidence_gaps
        )

        needs_further_research = self._determine_if_research_needed(
            challenged_findings,
            detected_biases,
            contradictions,
            evidence_gaps,
            revised_confidence
        )

        recommendations = self._generate_recommendations(
            challenged_findings,
            detected_biases,
            contradictions,
            evidence_gaps,
            counter_queries
        )

        return {
            "challenged_findings": challenged_findings,
            "detected_biases": detected_biases,
            "contradictory_evidence": contradictions,
            "evidence_gaps": evidence_gaps,
            "counter_search_queries": counter_queries,
            "original_confidence": original_confidence,
            "revised_confidence": revised_confidence,
            "confidence_factors": {
                "conclusion_challenges": len(challenged_findings),
                "biases_detected": len(detected_biases),
                "contradictions_found": len(contradictions),
                "evidence_gaps_found": len(evidence_gaps)
            },
            "recommendations": recommendations,
            "debate_round": 1,
            "needs_further_research": needs_further_research,
            "timestamp": datetime.now().isoformat()
        }

    async def _challenge_conclusions(
        self,
        synthesis_results: Dict[str, Any],
        findings: List[ResearchFinding],
        search_results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Challenge the conclusions of the synthesis."""
        challenges = []

        key_findings = synthesis_results.get("key_findings", [])

        for idx, finding_data in enumerate(key_findings):
            topic = finding_data.get("topic", f"Finding {idx + 1}")
            content = finding_data.get("content", "")
            confidence = finding_data.get("confidence", 0.7)
            sources = finding_data.get("sources", [])
            source_count = finding_data.get("source_count", 0)

            challenge_reasons = []

            # Challenge 1: Too few sources
            if source_count < 2:
                challenge_reasons.append({
                    "type": "insufficient_sources",
                    "reason": f"Only {source_count} source(s) support this finding, which may not be sufficient for robust conclusions"
                })

            # Challenge 2: High confidence without high credibility
            if confidence > 0.8 and source_count < 3:
                challenge_reasons.append({
                    "type": "overconfidence",
                    "reason": f"Confidence level ({confidence:.0%}) seems high given the limited number of sources"
                })

            # Challenge 3: Vague or ambiguous wording
            vague_terms = ["may", "might", "could", "possibly", "some", "many", "several"]
            found_vague = [term for term in vague_terms if term in content.lower()]
            if found_vague and confidence > 0.7:
                challenge_reasons.append({
                    "type": "vague_language",
                    "reason": f"Finding contains vague terms ({', '.join(found_vague)}) but has relatively high confidence",
                    "terms": found_vague
                })

            # Challenge 4: Potential alternative interpretations
            if content:
                alternate = self._generate_alternate_interpretation(content, topic)
                if alternate:
                    challenge_reasons.append({
                        "type": "alternative_interpretation",
                        "reason": "The evidence could support an alternative interpretation",
                        "alternative": alternate
                    })

            if challenge_reasons:
                # Determine severity based on number and type of challenges
                severity = "low"
                if len(challenge_reasons) >= 2:
                    severity = "medium"
                if any(c["type"] in ["insufficient_sources", "overconfidence"] for c in challenge_reasons):
                    severity = "medium"

                challenges.append({
                    "finding_id": f"finding_{idx}",
                    "topic": topic,
                    "original_content": content,
                    "original_confidence": confidence,
                    "challenges": challenge_reasons,
                    "severity": severity,
                    "alternate_interpretation": challenge_reasons[-1].get("alternative") if challenge_reasons else None
                })

        # Also challenge findings from context
        for idx, finding in enumerate([f for f in findings if f.confidence > 0.8][:3]):
            if len(finding.sources) < 2:
                challenges.append({
                    "finding_id": f"context_finding_{idx}",
                    "topic": finding.topic,
                    "original_content": finding.content,
                    "original_confidence": finding.confidence,
                    "challenges": [{
                        "type": "limited_source_diversity",
                        "reason": f"High-confidence finding only cites {len(finding.sources)} source(s)"
                    }],
                    "severity": "medium"
                })

        return challenges

    async def _detect_biases(
        self,
        synthesis_results: Dict[str, Any],
        search_results: List[Dict[str, Any]],
        source_validations: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Detect cognitive biases in the research."""
        biases = []

        # Check for confirmation bias
        confirmation_bias = self._check_confirmation_bias(search_results, synthesis_results)
        if confirmation_bias:
            biases.append(confirmation_bias)

        # Check for selection bias
        selection_bias = self._check_selection_bias(search_results, source_validations)
        if selection_bias:
            biases.append(selection_bias)

        # Check for availability heuristic
        availability_bias = self._check_availability_heuristic(search_results)
        if availability_bias:
            biases.append(availability_bias)

        # Check for anchoring bias
        anchoring_bias = self._check_anchoring_bias(synthesis_results)
        if anchoring_bias:
            biases.append(anchoring_bias)

        return biases

    def _check_confirmation_bias(
        self,
        search_results: List[Dict[str, Any]],
        synthesis_results: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Check for confirmation bias - seeking confirming evidence."""
        if not search_results:
            return None

        # Check if search queries are all framed to confirm rather than disconfirm
        queries = []
        for group in search_results:
            sub_query = group.get("sub_query", {})
            query_text = sub_query.get("query", "").lower()
            queries.append(query_text)

        # Look for query patterns that only seek confirmation
        confirming_patterns = ["benefits of", "advantages of", "why is", "how does", "importance of"]
        disconfirming_patterns = ["risks of", "disadvantages of", "problems with", "criticisms of", "limitations of"]

        confirming_count = sum(1 for q in queries if any(p in q for p in confirming_patterns))
        disconfirming_count = sum(1 for q in queries if any(p in q for p in disconfirming_patterns))

        if confirming_count > 0 and disconfirming_count == 0 and len(queries) >= 3:
            return {
                "type": "confirmation_bias",
                "description": "Search queries appear to seek confirming evidence without looking for disconfirming evidence",
                "evidence": {
                    "confirming_queries_count": confirming_count,
                    "disconfirming_queries_count": 0,
                    "total_queries": len(queries)
                },
                "severity": "medium"
            }

        return None

    def _check_selection_bias(
        self,
        search_results: List[Dict[str, Any]],
        source_validations: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Check for selection bias in sources."""
        all_urls = set()
        domains = set()

        for group in search_results:
            results = group.get("results", [])
            for result in results:
                url = result.get("url", "")
                if url:
                    all_urls.add(url)
                    domain = self._extract_domain(url)
                    if domain:
                        domains.add(domain)

        # Check domain diversity
        if len(all_urls) >= 5 and len(domains) <= 2:
            return {
                "type": "selection_bias",
                "description": "Limited diversity of source domains may indicate selection bias",
                "evidence": {
                    "total_sources": len(all_urls),
                    "unique_domains": len(domains),
                    "domains": list(domains)
                },
                "severity": "medium"
            }

        return None

    def _check_availability_heuristic(
        self,
        search_results: List[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        """Check for availability heuristic - relying on easily recalled info."""
        # Check if results are dominated by recent or easily accessible sources
        # Simplified: check if all results come from first page or same type

        if len(search_results) <= 1:
            return None

        # Check if search strategy is too narrow
        query_types = set()
        for group in search_results:
            sub_query = group.get("sub_query", {})
            q_type = sub_query.get("type", "general")
            query_types.add(q_type)

        if len(query_types) == 1 and len(search_results) >= 3:
            return {
                "type": "availability_heuristic",
                "description": "Search strategy may be too narrow, relying on a single type of information source",
                "evidence": {
                    "query_types_used": list(query_types),
                    "total_search_groups": len(search_results)
                },
                "severity": "low"
            }

        return None

    def _check_anchoring_bias(
        self,
        synthesis_results: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Check for anchoring bias - over-reliance on first piece of info."""
        patterns = synthesis_results.get("patterns", [])
        key_findings = synthesis_results.get("key_findings", [])

        # Simplified check: if confidence is very high early on without full evidence
        if key_findings and len(key_findings) == 1:
            first_confidence = key_findings[0].get("confidence", 0)
            if first_confidence > 0.9:
                return {
                    "type": "anchoring_bias",
                    "description": "Single finding with very high confidence may indicate anchoring bias",
                    "evidence": {
                        "single_finding_confidence": first_confidence,
                        "total_findings": len(key_findings)
                    },
                    "severity": "low"
                }

        return None

    async def _find_contradictions(
        self,
        synthesis_results: Dict[str, Any],
        search_results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Find contradictions in the evidence."""
        contradictions = []

        # Get conflicts from synthesis
        synthesis_conflicts = synthesis_results.get("conflicts", [])
        for conflict in synthesis_conflicts:
            contradictions.append({
                "type": conflict.get("type", "unknown_conflict"),
                "description": conflict.get("description", "Conflict identified in synthesis"),
                "details": conflict,
                "severity": conflict.get("severity", "medium")
            })

        # Look for additional contradictions in snippets
        snippet_pairs = []
        for group in search_results:
            results = group.get("results", [])
            for result in results:
                snippet = result.get("snippet", "").lower()
                if snippet:
                    snippet_pairs.append({
                        "url": result.get("url", ""),
                        "snippet": snippet
                    })

        # Simple contradiction detection: look for opposing terms
        opposing_pairs = [
            ("increase", "decrease"),
            ("raise", "lower"),
            ("benefit", "harm"),
            ("advantage", "disadvantage"),
            ("positive", "negative"),
            ("support", "oppose"),
            ("effective", "ineffective"),
            ("safe", "dangerous")
        ]

        for pos_term, neg_term in opposing_pairs:
            pos_sources = set()
            neg_sources = set()

            for pair in snippet_pairs:
                if pos_term in pair["snippet"]:
                    pos_sources.add(pair["url"])
                if neg_term in pair["snippet"]:
                    neg_sources.add(pair["url"])

            # If both terms appear in different sources, flag potential contradiction
            if pos_sources and neg_sources and pos_sources.isdisjoint(neg_sources):
                contradictions.append({
                    "type": "potential_contradiction",
                    "description": f"Different sources use opposing terms: '{pos_term}' vs '{neg_term}'",
                    "details": {
                        "positive_term": pos_term,
                        "negative_term": neg_term,
                        "positive_sources": list(pos_sources)[:3],
                        "negative_sources": list(neg_sources)[:3]
                    },
                    "severity": "low"
                })

        # Limit contradictions to avoid noise
        return contradictions[:5]

    async def _assess_evidence_sufficiency(
        self,
        synthesis_results: Dict[str, Any],
        findings: List[ResearchFinding],
        search_results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Assess the sufficiency of evidence for conclusions."""
        gaps = []

        # Check source summary
        source_summary = synthesis_results.get("source_summary", {})
        total_sources = source_summary.get("total_sources", 0)
        credible_sources = source_summary.get("credible_sources", 0)

        # Gap 1: Few total sources
        if total_sources < 3:
            gaps.append({
                "type": "limited_sources",
                "description": f"Only {total_sources} unique sources were found",
                "current": total_sources,
                "recommended": 5,
                "severity": "high" if total_sources < 2 else "medium"
            })

        # Gap 2: Few credible sources
        if credible_sources < 2 and total_sources > 0:
            gaps.append({
                "type": "limited_credible_sources",
                "description": f"Only {credible_sources} high-credibility sources",
                "current": credible_sources,
                "recommended": 3,
                "severity": "medium"
            })

        # Gap 3: Check knowledge gaps from synthesis
        synthesis_gaps = synthesis_results.get("knowledge_gaps", [])
        for gap in synthesis_gaps:
            gaps.append({
                "type": gap.get("type", "knowledge_gap"),
                "description": gap.get("description", "Knowledge gap identified"),
                "details": gap,
                "severity": gap.get("severity", "medium")
            })

        # Gap 4: Check concept coverage
        key_concepts = synthesis_results.get("key_concepts", [])
        if key_concepts and len(key_concepts) < 3:
            gaps.append({
                "type": "limited_concept_coverage",
                "description": "Limited range of key concepts identified",
                "concepts_found": key_concepts,
                "severity": "low"
            })

        # Gap 5: Recency check (simplified - we don't have dates, just note limitation)
        gaps.append({
            "type": "recency_unknown",
            "description": "Unable to verify recency of sources without date analysis",
            "severity": "low"
        })

        return gaps

    async def _generate_counter_search_queries(
        self,
        synthesis_results: Dict[str, Any],
        findings: List[ResearchFinding]
    ) -> List[Dict[str, Any]]:
        """Generate counter search queries to falsify conclusions."""
        queries = []

        key_concepts = synthesis_results.get("key_concepts", [])
        key_findings = synthesis_results.get("key_findings", [])

        # Generate negative queries for each concept
        for concept in key_concepts[:3]:
            queries.append({
                "query": f"risks and disadvantages of {concept}",
                "purpose": f"Search for negative aspects of '{concept}' that may have been overlooked",
                "type": "disconfirmation"
            })
            queries.append({
                "query": f"criticisms of {concept}",
                "purpose": f"Find critical perspectives on '{concept}'",
                "type": "perspective_balance"
            })
            queries.append({
                "query": f"limitations of {concept}",
                "purpose": f"Identify boundaries and limitations of '{concept}'",
                "type": "boundary_testing"
            })

        # Generate alternative hypothesis queries
        for finding in key_findings[:2]:
            topic = finding.get("topic", "")
            if topic:
                queries.append({
                    "query": f"evidence against {topic}",
                    "purpose": f"Search for evidence that contradicts the finding about '{topic}'",
                    "type": "falsification"
                })

        # Generate diversity queries
        queries.append({
            "query": "alternative perspectives",
            "purpose": "Find alternative viewpoints not represented in current findings",
            "type": "perspective_diversity"
        })

        return queries[:10]

    async def _revise_confidence(
        self,
        original_confidence: float,
        challenged_findings: List[Dict[str, Any]],
        detected_biases: List[Dict[str, Any]],
        contradictions: List[Dict[str, Any]],
        evidence_gaps: List[Dict[str, Any]]
    ) -> float:
        """Revise confidence based on red team analysis."""
        confidence = original_confidence

        # Penalize for challenged findings
        high_severity_challenges = [c for c in challenged_findings if c.get("severity") == "high"]
        med_severity_challenges = [c for c in challenged_findings if c.get("severity") == "medium"]

        confidence -= len(high_severity_challenges) * 0.1
        confidence -= len(med_severity_challenges) * 0.05

        # Penalize for biases
        for bias in detected_biases:
            severity = bias.get("severity", "low")
            if severity == "high":
                confidence -= 0.1
            elif severity == "medium":
                confidence -= 0.05
            else:
                confidence -= 0.02

        # Penalize for contradictions
        high_severity_contradictions = [c for c in contradictions if c.get("severity") == "high"]
        confidence -= len(high_severity_contradictions) * 0.08

        # Penalize for evidence gaps
        high_severity_gaps = [g for g in evidence_gaps if g.get("severity") == "high"]
        med_severity_gaps = [g for g in evidence_gaps if g.get("severity") == "medium"]

        confidence -= len(high_severity_gaps) * 0.07
        confidence -= len(med_severity_gaps) * 0.03

        # Ensure confidence stays within bounds
        return max(0.1, min(1.0, confidence))

    def _determine_if_research_needed(
        self,
        challenged_findings: List[Dict[str, Any]],
        detected_biases: List[Dict[str, Any]],
        contradictions: List[Dict[str, Any]],
        evidence_gaps: List[Dict[str, Any]],
        revised_confidence: float
    ) -> bool:
        """Determine if further research is needed."""
        # If confidence drops below threshold
        if revised_confidence < 0.6:
            return True

        # If there are high-severity challenges
        high_severity_challenges = [c for c in challenged_findings if c.get("severity") == "high"]
        if high_severity_challenges:
            return True

        # If there are multiple medium-severity issues
        med_severity_count = (
            len([c for c in challenged_findings if c.get("severity") == "medium"]) +
            len([b for b in detected_biases if b.get("severity") == "medium"]) +
            len([g for g in evidence_gaps if g.get("severity") == "medium"])
        )
        if med_severity_count >= 3:
            return True

        # If there are significant contradictions
        if len([c for c in contradictions if c.get("severity") in ["high", "medium"]]) >= 2:
            return True

        return False

    def _generate_recommendations(
        self,
        challenged_findings: List[Dict[str, Any]],
        detected_biases: List[Dict[str, Any]],
        contradictions: List[Dict[str, Any]],
        evidence_gaps: List[Dict[str, Any]],
        counter_queries: List[Dict[str, Any]]
    ) -> List[str]:
        """Generate actionable recommendations."""
        recommendations = []

        if challenged_findings:
            recommendations.append(
                f"Review and address the {len(challenged_findings)} challenged findings, "
                f"especially those with medium or high severity."
            )

        if detected_biases:
            bias_types = [b.get("type", "unknown") for b in detected_biases]
            recommendations.append(
                f"Address detected biases: {', '.join(bias_types)}. Consider broadening search criteria."
            )

        if contradictions:
            recommendations.append(
                f"Investigate the {len(contradictions)} identified contradictions to determine which information is most reliable."
            )

        if evidence_gaps:
            high_gaps = [g for g in evidence_gaps if g.get("severity") == "high"]
            if high_gaps:
                recommendations.append(
                    f"Prioritize filling the {len(high_gaps)} high-severity evidence gaps."
                )

        if counter_queries:
            recommendations.append(
                f"Consider running {len(counter_queries)} counter-search queries to validate and challenge current findings."
            )

        # General recommendations
        recommendations.append(
            "Seek out sources with opposing viewpoints to ensure balanced coverage."
        )

        recommendations.append(
            "Document the rationale for confidence adjustments in the final report."
        )

        return recommendations

    def _generate_alternate_interpretation(self, content: str, topic: str) -> Optional[str]:
        """Generate an alternative interpretation of the evidence."""
        if not content:
            return None

        # Simple alternative interpretations based on common patterns
        interpretations = [
            f"The correlation observed for '{topic}' may not imply causation - other factors could be responsible.",
            f"The findings about '{topic}' might be context-dependent and not universally applicable.",
            f"The observed pattern for '{topic}' could be temporary rather than a long-term trend.",
            f"There may be confounding variables that explain the findings about '{topic}'.",
            f"The significance of '{topic}' might be overstated due to limited sample size or scope."
        ]

        return random.choice(interpretations)

    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        if not url:
            return ""
        match = re.search(r'https?://(?:www\.)?([^/]+)', url)
        return match.group(1) if match else url

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Determine if red team should handoff back to synthesizer or to deep research."""
        if not result.success:
            return None

        analysis = result.output
        if not analysis:
            return None

        # If needs further research, handoff to DeepResearcher
        if analysis.get("needs_further_research", False):
            counter_queries = analysis.get("counter_search_queries", [])
            return HandoffRequest(
                from_agent=self.name,
                to_agent="DeepResearcherAgent",
                reason=HandoffReason.DEEP_DIVE_REQUIRED,
                reason_description="Red team identified significant issues requiring further research",
                context_summary=f"Red team analysis found issues that need deeper investigation",
                deliverables=await self.prepare_deliverables(context),
                next_steps=f"Conduct deep research using counter-queries: {[q.get('query', '') for q in counter_queries[:3]]}"
            )

        # Otherwise, handoff to ReportWriter
        return HandoffRequest(
            from_agent=self.name,
            to_agent="ReportWriterAgent",
            reason=HandoffReason.WORKFLOW_NEXT,
            reason_description="Red team validation complete, proceed to report",
            context_summary=f"Red team analysis completed with {len(analysis.get('challenged_findings', []))} challenges",
            deliverables=await self.prepare_deliverables(context),
            next_steps="Generate final report including red team analysis"
        )
