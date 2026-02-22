"""Source Validator Agent - Validates source credibility and information accuracy."""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from datetime import datetime
import re

from ..base import BaseAgent, AgentResult, AgentCapability, HandoffRequest, HandoffReason
from ..context import AgentContext, ResearchFinding


@dataclass
class SourceCredibility:
    """Assessment of source credibility."""
    url: str
    domain: str
    credibility_score: float  # 0-1
    credibility_level: str  # high, medium, low, unknown
    factors: List[str]  # reasons for score
    checks: Dict[str, bool]  # specific checks performed


@dataclass
class ValidationResult:
    """Result of information validation."""
    claim: str
    source: str
    validation_status: str  # verified, partially_verified, unverified, contradicted
    confidence: float
    cross_references: List[str]
    notes: str


class SourceValidatorAgent(BaseAgent):
    """
    Source Validator Agent - Validates source credibility and cross-references information.

    Capabilities:
    - Assess source credibility based on domain, content, and metadata
    - Cross-reference information across multiple sources
    - Detect potential biases in sources
    - Flag information requiring additional verification
    """

    def __init__(self, llm_config: Optional[Dict[str, Any]] = None):
        instructions = """You are a Source Validation Expert. Your task is to validate the credibility and accuracy of information sources.

When given search results or information, you must:
1. Assess the credibility of each source based on:
   - Domain reputation (edu, gov, org vs unknown sites)
   - Content quality and professionalism
   - Author credentials if available
   - Publication date and freshness
   - Presence of citations or references

2. Cross-reference important claims across multiple sources
3. Identify potential biases or conflicts of interest
4. Flag information that needs additional verification
5. Produce a validation report with confidence scores

Output your validation in a structured format with:
- source_credibility: List of sources with credibility scores
- validation_summary: Overall confidence in the information
- concerns: Any issues or red flags identified
- recommendations: Suggested next steps for validation

Be thorough and skeptical - quality research depends on reliable sources."""

        super().__init__(
            name="SourceValidatorAgent",
            instructions=instructions,
            tools=[],
            llm_config=llm_config,
            handoff_options=[
                "InformationSynthesizerAgent",
                "DeepResearcherAgent",
                "SearchExecutorAgent"
            ]
        )

        # Known credible domains (simplified - would be more comprehensive in production)
        self.high_credibility_domains = {
            'edu', 'gov', 'ac.uk', 'ac.jp', 'ac.in',  # Academic/government
            'nature.com', 'science.org', 'ieee.org', 'acm.org',  # Scientific
            'who.int', 'un.org', 'worldbank.org',  # International orgs
            'reuters.com', 'ap.org', 'bloomberg.com',  # News agencies
            'wikipedia.org'  # Reference (with caveats)
        }

        self.low_credibility_indicators = [
            'blogspot', 'wordpress.com', 'medium.com',  # User-generated (varies)
            'clickbait', 'sponsored', 'advertorial',
            'conspiracy', 'fake-news'  # Known problematic
        ]

    def _register_capabilities(self):
        """Register agent capabilities."""
        self.capabilities.extend([
            AgentCapability(
                name="source_credibility_assessment",
                description="Assess the credibility of information sources",
                input_types=["source_urls", "content_metadata"],
                output_types=["credibility_scores", "trust_assessment"],
                complexity="medium"
            ),
            AgentCapability(
                name="cross_reference_validation",
                description="Cross-reference information across multiple sources",
                input_types=["claims", "source_materials"],
                output_types=["validation_results", "consensus_assessment"],
                complexity="high"
            ),
            AgentCapability(
                name="bias_detection",
                description="Detect potential biases in sources",
                input_types=["source_content", "author_info"],
                output_types=["bias_assessment", "conflict_flags"],
                complexity="high"
            )
        ])

    async def execute(self, context: AgentContext) -> AgentResult:
        """Execute source validation."""
        start_time = datetime.now()

        try:
            # Get search results from shared memory
            search_results = await self.shared_memory.read(
                "search_results",
                self.name,
                []
            )

            if not search_results:
                return AgentResult(
                    success=False,
                    output=None,
                    context_updates={},
                    message="No search results found to validate",
                    execution_time=(datetime.now() - start_time).total_seconds(),
                    confidence=0.0
                )

            # Validate each set of results
            all_validations = []
            total_sources = 0
            credible_sources = 0

            for search_group in search_results:
                sub_query = search_group.get("sub_query", {})
                results = search_group.get("results", [])

                for result in results:
                    total_sources += 1
                    validation = self._validate_source(result)
                    all_validations.append(validation)

                    if validation.credibility_level in ["high", "medium"]:
                        credible_sources += 1

            # Calculate overall confidence
            credibility_ratio = credible_sources / total_sources if total_sources > 0 else 0

            # Store validation results
            validation_summary = {
                "total_sources": total_sources,
                "credible_sources": credible_sources,
                "credibility_ratio": credibility_ratio,
                "validations": [
                    {
                        "url": v.url,
                        "credibility_level": v.credibility_level,
                        "score": v.credibility_score
                    }
                    for v in all_validations[:20]  # Limit stored data
                ]
            }

            await self.shared_memory.write(
                "source_validations",
                validation_summary,
                self.name
            )

            # Create finding
            finding = ResearchFinding(
                topic="Source Validation",
                content=f"Validated {total_sources} sources. {credible_sources} ({credibility_ratio*100:.1f}%) are credible.",
                confidence=credibility_ratio,
                sources=[v.url for v in all_validations[:10]],
                contributed_by=self.name
            )

            await context.add_finding(finding)

            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=True,
                output=validation_summary,
                context_updates={
                    "sources_validated": total_sources,
                    "credible_sources": credible_sources,
                    "credibility_ratio": credibility_ratio
                },
                message=f"Validated {total_sources} sources, {credible_sources} credible",
                execution_time=duration,
                confidence=credibility_ratio
            )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=False,
                output=None,
                context_updates={"error": str(e)},
                message=f"Source validation failed: {str(e)}",
                execution_time=duration,
                confidence=0.0
            )

    def _validate_source(self, result: Dict[str, Any]) -> SourceCredibility:
        """Validate a single source."""
        url = result.get("url", "")
        domain = self._extract_domain(url)
        snippet = str(result.get("snippet", "") or "")
        content = str(result.get("content", "") or "")
        effective_text = (snippet.strip() or content.strip())
        title = str(result.get("title", "") or "").strip()

        checks = {
            "has_https": url.startswith("https://"),
            "known_domain": domain in self.high_credibility_domains,
            "no_suspicious_keywords": not any(
                indicator in url.lower()
                for indicator in self.low_credibility_indicators
            ),
            "has_content": len(effective_text) > 50,
            "has_title": len(title) > 0
        }

        # Calculate score
        score = sum(checks.values()) / len(checks)

        # Determine level
        if score >= 0.8:
            level = "high"
        elif score >= 0.5:
            level = "medium"
        else:
            level = "low"

        # Determine factors
        factors = [
            name.replace("_", " ").title()
            for name, passed in checks.items()
            if passed
        ]

        return SourceCredibility(
            url=url,
            domain=domain,
            credibility_score=score,
            credibility_level=level,
            factors=factors,
            checks=checks
        )

    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            domain = parsed.netloc.lower()

            # Remove www.
            if domain.startswith("www."):
                domain = domain[4:]

            return domain
        except Exception:
            return ""

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Determine if search results should be synthesized."""
        if not result.success:
            return None

        # Handoff to synthesizer
        return HandoffRequest(
            from_agent=self.name,
            to_agent="InformationSynthesizerAgent",
            reason=HandoffReason.WORKFLOW_NEXT,
            reason_description="Search complete, synthesize findings",
            context_summary=f"Searched and validated {result.output.get('total_sources', 0)} sources",
            deliverables=await self.prepare_deliverables(context),
            next_steps="Synthesize validated search results into findings"
        )
