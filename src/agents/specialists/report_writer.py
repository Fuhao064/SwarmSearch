"""Report Writer Agent - Generates comprehensive research reports."""

from typing import Dict, Any, List, Optional
from datetime import datetime
from urllib.parse import urlparse

from ..base import BaseAgent, AgentResult, AgentCapability, HandoffRequest, HandoffReason
from ..context import AgentContext, ResearchFinding


class ReportWriterAgent(BaseAgent):
    """
    Report Writer Agent - Generates final comprehensive research reports.

    Capabilities:
    - Integrate all research findings into coherent reports
    - Generate structured reports with proper sections
    - Add citations and source references
    - Create executive summaries
    - Format output as markdown or other formats
    """

    def __init__(self, llm_config: Optional[Dict[str, Any]] = None):
        instructions = """你是报告撰写专家。你的任务是创建全面、结构良好的研究报告。

当收到研究发现和数据时，你必须：
1. 审查所有发现、来源和综合结果
2. 创建结构清晰的报告，包含明确的章节：
   - 执行摘要
   - 引言/背景
   - 关键发现（按主题组织）
   - 分析与讨论
   - 结论
   - 建议（如适用）
   - 来源与参考文献

3. 确保所有主张都有适当的来源引用
4. 以清晰、专业、客观的语气撰写
5. 包含具体的数据点和证据
6. 承认局限性和不确定性
7. 使用适当的 Markdown 格式

报告应该全面而简洁，基于所进行的研究提供有价值的洞察。

以 Markdown 格式输出完整报告，准备好用于演示或发布。"""

        super().__init__(
            name="ReportWriterAgent",
            instructions=instructions,
            tools=[],
            llm_config=llm_config,
            handoff_options=["MasterAgent"]  # Return to master
        )

    def _register_capabilities(self):
        """Register agent capabilities."""
        self.capabilities.extend([
            AgentCapability(
                name="report_generation",
                description="Generate comprehensive research reports",
                input_types=["research_findings", "sources", "syntheses"],
                output_types=["research_report", "markdown_document"],
                complexity="high"
            ),
            AgentCapability(
                name="citation_management",
                description="Add proper citations and references to reports",
                input_types=["report_draft", "source_materials"],
                output_types=["cited_report", "reference_list"],
                complexity="medium"
            ),
            AgentCapability(
                name="executive_summary_creation",
                description="Create concise executive summaries",
                input_types=["full_report"],
                output_types=["executive_summary"],
                complexity="medium"
            )
        ])

    async def execute(self, context: AgentContext) -> AgentResult:
        """Execute report writing."""
        print(f"[DEBUG] ReportWriterAgent.execute() started", flush=True)
        start_time = datetime.now()

        try:
            # Get all findings from context
            print(f"[DEBUG] Getting findings from context...", flush=True)
            findings = context.findings
            print(f"[DEBUG] Findings count: {len(findings)}", flush=True)

            # Get synthesis results
            print(f"[DEBUG] Getting synthesis_results from shared memory...", flush=True)
            synthesis = await self.shared_memory.read(
                "synthesis_results",
                self.name,
                {}
            )
            print(f"[DEBUG] Synthesis loaded: {list(synthesis.keys()) if synthesis else 'None'}", flush=True)

            # Get deep research results if available
            print(f"[DEBUG] Getting deep_research_results from shared memory...", flush=True)
            deep_research = await self.shared_memory.read(
                "deep_research_results",
                self.name,
                None
            )
            print(f"[DEBUG] Deep research loaded: {deep_research is not None}", flush=True)

            # Get source validations
            print(f"[DEBUG] Getting source_validations from shared memory...", flush=True)
            validations = await self.shared_memory.read(
                "source_validations",
                self.name,
                {}
            )
            print(f"[DEBUG] Validations loaded: {list(validations.keys()) if validations else 'None'}", flush=True)

            # Get red team analysis
            print(f"[DEBUG] Getting red_team_analysis from shared memory...", flush=True)
            red_team_analysis = await self.shared_memory.read(
                "red_team_analysis",
                self.name,
                None
            )
            print(f"[DEBUG] Red team loaded: {red_team_analysis is not None}", flush=True)

            # Get raw search results for evidence grounding
            print(f"[DEBUG] Getting search_results from shared memory...", flush=True)
            search_results = await self.shared_memory.read(
                "search_results",
                self.name,
                []
            )
            print(f"[DEBUG] Search results loaded: {len(search_results) if search_results else 0}", flush=True)

            # Generate the report
            print(f"[DEBUG] Calling _generate_report...", flush=True)
            report = await self._generate_report(
                context.query,
                findings,
                synthesis,
                deep_research,
                validations,
                red_team_analysis,
                search_results
            )
            print(f"[DEBUG] _generate_report completed", flush=True)
            
            # Handle translation if requested
            if context.metadata.get("generate_bilingual", False):
                self._emit_progress(context, "translating_report", status="started")
                report = await self._translate_report(report)
                self._emit_progress(context, "translating_report", status="completed")

            # Store the report
            await self.shared_memory.write(
                "final_report",
                report,
                self.name
            )

            # Create finding for the report
            finding = ResearchFinding(
                topic="Research Report",
                content=f"Comprehensive research report generated covering {len(findings)} findings.",
                confidence=0.9,
                sources=["all_research_sources"],
                contributed_by=self.name,
                metadata={
                    "report_sections": len(report.get("sections", [])),
                    "total_words": report.get("word_count", 0)
                }
            )

            await context.add_finding(finding)

            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=True,
                output=report,
                context_updates={
                    "report_generated": True,
                    "report_sections": len(report.get("sections", [])),
                    "findings_included": len(findings)
                },
                message=f"Research report generated with {len(report.get('sections', []))} sections",
                execution_time=duration,
                confidence=0.9
            )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=False,
                output=None,
                context_updates={"error": str(e)},
                message=f"Report generation failed: {str(e)}",
                execution_time=duration,
                confidence=0.0
            )

    async def _generate_report(
        self,
        original_query: str,
        findings: List[ResearchFinding],
        synthesis: Dict[str, Any],
        deep_research: Optional[Dict[str, Any]],
        validations: Dict[str, Any],
        red_team_analysis: Optional[Dict[str, Any]] = None,
        search_results: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Generate the research report."""
        print(f"[DEBUG] ReportWriterAgent._generate_report() started", flush=True)
        print(f"[DEBUG]   original_query: {original_query[:50]}...", flush=True)
        print(f"[DEBUG]   findings count: {len(findings)}", flush=True)
        print(f"[DEBUG]   synthesis keys: {list(synthesis.keys()) if synthesis else 'None'}", flush=True)

        evidence_entries = self._extract_evidence_entries(search_results or [])
        print(f"[DEBUG]   evidence_entries count: {len(evidence_entries)}", flush=True)
        if not evidence_entries:
            return self._generate_insufficient_data_report(
                original_query=original_query,
                findings=findings,
                synthesis=synthesis,
                deep_research=deep_research,
                validations=validations,
                red_team_analysis=red_team_analysis,
            )

        # Filter findings to only those relevant to the original query
        # findings = self._filter_relevant_findings(findings, original_query)
        # Note: _filter_relevant_findings method is not implemented, skipping filtering

        # Build sections
        sections = []

        # Executive Summary
        sections.append({
            "title": "Executive Summary",
            "content": self._generate_executive_summary(
                original_query, findings, synthesis, red_team_analysis
            )
        })

        # Introduction
        sections.append({
            "title": "Introduction",
            "content": self._generate_introduction(original_query)
        })

        # Evidence Snapshot
        sections.append({
            "title": "Evidence Snapshot",
            "content": self._generate_evidence_snapshot_section(evidence_entries)
        })

        # Key Findings
        if findings:
            sections.append({
                "title": "Key Findings",
                "content": self._generate_key_findings_section(findings)
            })
        else:
            sections.append({
                "title": "Key Findings",
                "content": self._generate_evidence_based_findings(evidence_entries)
            })

        # Analysis and Synthesis
        if synthesis:
            sections.append({
                "title": "Analysis and Synthesis",
                "content": self._generate_synthesis_section(synthesis)
            })

        # Red Team Validation
        if red_team_analysis:
            sections.append({
                "title": "Red Team Validation",
                "content": self._generate_red_team_section(red_team_analysis)
            })

        # Deep Research Results
        if deep_research:
            sections.append({
                "title": "Deep Dive Research",
                "content": self._generate_deep_research_section(deep_research)
            })

        # Source Analysis
        if validations:
            sections.append({
                "title": "Source Analysis",
                "content": self._generate_source_section(validations)
            })

        # Conclusions
        sections.append({
            "title": "Conclusions",
            "content": self._generate_conclusions(
                original_query=original_query,
                findings=findings,
                synthesis=synthesis,
                red_team_analysis=red_team_analysis,
                evidence_entries=evidence_entries,
            )
        })

        # Recommendations (if applicable)
        sections.append({
            "title": "Recommendations",
            "content": self._generate_recommendations(findings, synthesis, red_team_analysis)
        })

        # Calculate word count
        word_count = sum(
            len(section.get("content", "").split())
            for section in sections
        )

        # Build full markdown
        markdown = f"# Research Report: {original_query}\n\n"
        for section in sections:
            markdown += f"## {section['title']}\n\n"
            markdown += f"{section['content']}\n\n"

        return {
            "title": f"Research Report: {original_query}",
            "original_query": original_query,
            "sections": sections,
            "word_count": word_count,
            "markdown": markdown,
            "generation_timestamp": datetime.now().isoformat(),
            "statistics": {
                "total_findings": len(findings),
                "synthesis_confidence": synthesis.get("overall_confidence", 0),
                "sections_count": len(sections)
            }
        }

    def _generate_executive_summary(
        self,
        original_query: str,
        findings: List[ResearchFinding],
        synthesis: Dict[str, Any],
        red_team_analysis: Optional[Dict[str, Any]] = None
    ) -> str:
        """Generate executive summary."""
        summary = f"This report presents research findings on: **{original_query}**\n\n"

        if findings:
            summary += f"**Key Discoveries:**\n"
            for i, finding in enumerate(findings[:5], 1):
                summary += f"{i}. {finding.topic}: {finding.content[:100]}... (confidence: {finding.confidence:.0%})\n"
            summary += "\n"

        if synthesis:
            key_findings = synthesis.get("key_findings", [])
            if key_findings:
                summary += f"**Synthesis:** {len(key_findings)} key findings were identified from multiple sources. "

            gaps = synthesis.get("knowledge_gaps", [])
            if gaps:
                summary += f"Research identified {len(gaps)} areas where additional investigation would be beneficial."

            original_confidence = synthesis.get("overall_confidence", 0)
            summary += f"\n\n**Overall Confidence (Pre-Red Team):** {original_confidence:.0%}"

        if red_team_analysis:
            revised_confidence = red_team_analysis.get("revised_confidence", original_confidence if synthesis else 0)
            challenged = red_team_analysis.get("challenged_findings", [])
            biases = red_team_analysis.get("detected_biases", [])

            summary += f"\n**Revised Confidence (Post-Red Team):** {revised_confidence:.0%}"
            if challenged or biases:
                summary += f"\n**Red Team Findings:** {len(challenged)} findings challenged, {len(biases)} potential biases identified"

        return summary

    def _generate_introduction(self, original_query: str) -> str:
        """Generate introduction section."""
        return f"""This research report investigates the topic: **{original_query}**

The research was conducted using a systematic approach involving multiple search strategies, source validation, and synthesis of findings from diverse sources. The goal was to provide a comprehensive, well-supported answer to the research question with high confidence.

**Methodology Overview:**
1. **Query Analysis** - The research query was analyzed to identify key concepts and formulate effective search strategies.
2. **Multi-Source Search** - Parallel searches were executed across multiple search tools and queries.
3. **Source Validation** - Retrieved sources were evaluated for credibility and reliability.
4. **Information Synthesis** - Findings from multiple sources were integrated and analyzed.
5. **Deep Research** - Where knowledge gaps were identified, additional targeted research was conducted.
6. **Report Generation** - All findings were compiled into this comprehensive report.

This structured approach ensures that the findings presented are well-supported, credible, and as comprehensive as possible given the available information."""

    def _generate_key_findings_section(
        self,
        findings: List[ResearchFinding]
    ) -> str:
        """Generate key findings section."""
        if not findings:
            return "No specific findings were recorded during the research process."

        content = f"The research generated **{len(findings)} distinct findings** across various aspects of the topic.\n\n"

        # Group findings by confidence level
        high_confidence = [f for f in findings if f.confidence >= 0.8]
        medium_confidence = [f for f in findings if 0.5 <= f.confidence < 0.8]
        low_confidence = [f for f in findings if f.confidence < 0.5]

        if high_confidence:
            content += "### High Confidence Findings\n\n"
            for i, finding in enumerate(high_confidence, 1):
                content += f"**{i}. {finding.topic}** (Confidence: {finding.confidence:.0%})\n\n"
                content += f"{finding.content}\n\n"
                if finding.sources:
                    content += f"*Sources: {', '.join(finding.sources[:3])}*\n\n"

        if medium_confidence:
            content += "### Medium Confidence Findings\n\n"
            for i, finding in enumerate(medium_confidence, 1):
                content += f"**{i}. {finding.topic}** (Confidence: {finding.confidence:.0%})\n\n"
                content += f"{finding.content}\n\n"

        if low_confidence:
            content += "### Findings Requiring Additional Verification\n\n"
            for i, finding in enumerate(low_confidence, 1):
                content += f"**{i}. {finding.topic}** (Confidence: {finding.confidence:.0%})\n\n"
                content += f"{finding.content[:200]}...\n\n"
                content += "*This finding has low confidence and should be verified with additional research.*\n\n"

        return content

    def _generate_synthesis_section(self, synthesis: Dict[str, Any]) -> str:
        """Generate synthesis section."""
        if not synthesis:
            return "No synthesis was performed."

        content = "### Analysis Overview\n\n"

        # Overall confidence
        overall_confidence = synthesis.get("overall_confidence", 0)
        content += f"**Overall Research Confidence:** {overall_confidence:.0%}\n\n"

        if overall_confidence >= 0.8:
            content += "The research has high confidence, with strong agreement across multiple credible sources.\n\n"
        elif overall_confidence >= 0.6:
            content += "The research has moderate confidence, with generally consistent findings but some gaps or conflicts.\n\n"
        else:
            content += "The research has lower confidence, indicating significant gaps, conflicts, or limited source diversity. Additional research is recommended.\n\n"

        # Patterns identified
        patterns = synthesis.get("patterns", [])
        if patterns:
            content += "### Patterns Identified\n\n"
            for i, pattern in enumerate(patterns[:5], 1):
                content += f"**{i}. {pattern.get('type', 'Pattern').title()}**\n\n"
                content += f"{pattern.get('description', '')}\n\n"
                if pattern.get('significance'):
                    content += f"*Significance: {pattern['significance']}*\n\n"

        # Conflicts detected
        conflicts = synthesis.get("conflicts", [])
        if conflicts:
            content += "### Conflicts and Contradictions\n\n"
            content += "The following conflicts were detected between sources:\n\n"
            for i, conflict in enumerate(conflicts[:5], 1):
                content += f"**{i}. {conflict.get('type', 'Conflict').replace('_', ' ').title()}**\n\n"
                content += f"{conflict.get('description', '')}\n\n"
                if conflict.get('severity'):
                    content += f"*Severity: {conflict['severity']}*\n\n"

        return content

    def _generate_deep_research_section(
        self,
        deep_research: Dict[str, Any]
    ) -> str:
        """Generate deep research section."""
        if not deep_research:
            return "No deep research was performed."

        content = f"### Deep Research Overview\n\n"
        content += f"**Knowledge Gaps Researched:** {deep_research.get('gaps_researched', 0)}\n\n"

        findings = deep_research.get("findings", [])
        if findings:
            content += "### Detailed Findings\n\n"
            for i, finding in enumerate(findings, 1):
                content += f"**{i}. {finding.get('gap_topic', 'Unknown Topic')}**\n\n"
                content += f"{finding.get('summary', '')}\n\n"
                content += f"*Confidence: {finding.get('confidence', 0):.0%}*\n\n"

                recommendations = finding.get("recommendations", [])
                if recommendations:
                    content += "**Recommendations:**\n"
                    for rec in recommendations:
                        content += f"- {rec}\n"
                    content += "\n"

        return content

    def _generate_source_section(self, validations: Dict[str, Any]) -> str:
        """Generate source analysis section."""
        if not validations:
            return "No source validation was performed."

        content = "### Source Credibility Analysis\n\n"
        content += f"**Total Sources Analyzed:** {validations.get('total_sources', 0)}\n\n"
        content += f"**Credible Sources:** {validations.get('credible_sources', 0)} "
        content += f"({validations.get('credibility_ratio', 0):.1%})\n\n"

        # List top credible sources
        validation_list = validations.get("validations", [])
        if validation_list:
            content += "### Most Credible Sources\n\n"
            credible = [v for v in validation_list if v.get("credibility_level") == "high"][:5]
            for i, v in enumerate(credible, 1):
                content += f"{i}. {v.get('url', 'Unknown')} "
                content += f"(Score: {v.get('credibility_score', 0):.2f})\n"
            content += "\n"

        return content

    def _extract_evidence_entries(self, search_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Extract normalized evidence entries from raw search results."""
        entries: List[Dict[str, Any]] = []
        seen = set()

        for group in search_results:
            query = str((group or {}).get("sub_query", {}).get("query", "") or "").strip()
            for result in (group or {}).get("results", []):
                url = str((result or {}).get("url", "") or "").strip()
                title = str((result or {}).get("title", "") or "").strip()
                snippet = str((result or {}).get("snippet", "") or "").strip()
                content = str((result or {}).get("content", "") or "").strip()

                text = snippet or (content[:320] if content else "") or title
                if not text:
                    continue

                dedupe_key = (url, title, text[:120])
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)

                domain = ""
                if url:
                    try:
                        domain = urlparse(url).netloc.lower()
                    except Exception:
                        domain = ""

                entries.append({
                    "query": query,
                    "url": url,
                    "title": title or "Untitled Result",
                    "snippet": text,
                    "domain": domain,
                    "relevance": float((result or {}).get("relevance_score", 0) or 0),
                })

        entries.sort(key=lambda x: x.get("relevance", 0), reverse=True)
        return entries

    def _generate_evidence_snapshot_section(self, evidence_entries: List[Dict[str, Any]]) -> str:
        """Generate an evidence snapshot to ground the report in retrieved data."""
        if not evidence_entries:
            return "No retrievable source evidence was available."

        unique_domains = {e.get("domain", "") for e in evidence_entries if e.get("domain")}
        unique_queries = {e.get("query", "") for e in evidence_entries if e.get("query")}

        content = "This section lists directly retrieved evidence snippets used in this report.\n\n"
        content += f"- Evidence items: {len(evidence_entries)}\n"
        content += f"- Unique domains: {len(unique_domains)}\n"
        content += f"- Covered sub-queries: {len(unique_queries)}\n\n"

        content += "### Sample Evidence\n\n"
        for i, item in enumerate(evidence_entries[:12], 1):
            title = item.get("title", "Untitled Result")
            url = item.get("url", "")
            snippet = item.get("snippet", "")[:220]
            query = item.get("query", "")

            if url:
                content += f"{i}. **[{title}]({url})**\n"
            else:
                content += f"{i}. **{title}**\n"
            if query:
                content += f"   - Query: `{query}`\n"
            content += f"   - Snippet: {snippet}\n\n"

        return content

    def _generate_evidence_based_findings(self, evidence_entries: List[Dict[str, Any]]) -> str:
        """Generate conservative findings directly from evidence snippets."""
        if not evidence_entries:
            return (
                "No evidence-based findings can be produced because no retrievable "
                "content/snippets were available."
            )

        content = (
            "No synthesized findings were available from upstream steps. "
            "The following direct observations are extracted from retrieved source snippets:\n\n"
        )

        for i, item in enumerate(evidence_entries[:10], 1):
            title = item.get("title", "Untitled Result")
            snippet = item.get("snippet", "")[:200]
            url = item.get("url", "")
            content += f"**{i}. {title}**\n\n"
            content += f"{snippet}\n\n"
            if url:
                content += f"*Source: {url}*\n\n"

        content += (
            "_Note: These are evidence excerpts, not fully validated conclusions. "
            "Use the Source Analysis and confidence indicators before making decisions._"
        )

        return content

    def _generate_insufficient_data_report(
        self,
        original_query: str,
        findings: List[ResearchFinding],
        synthesis: Dict[str, Any],
        deep_research: Optional[Dict[str, Any]],
        validations: Dict[str, Any],
        red_team_analysis: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Generate a complete diagnostic report when evidence retrieval fails."""
        sections = [
            {
                "title": "Executive Summary",
                "content": (
                    f"The research workflow completed for **{original_query}**, but no usable source "
                    "content/snippets were retrieved. This report provides diagnostic details and "
                    "actionable recovery steps instead of unsupported conclusions."
                ),
            },
            {
                "title": "Data Collection Status",
                "content": (
                    f"- Recorded findings in workflow: {len(findings)}\n"
                    f"- Validated sources: {validations.get('total_sources', 0) if validations else 0}\n"
                    f"- Credible sources: {validations.get('credible_sources', 0) if validations else 0}\n"
                    f"- Synthesis confidence: {synthesis.get('overall_confidence', 0) if synthesis else 0:.0%}\n"
                    f"- Deep research present: {'yes' if deep_research else 'no'}\n"
                    f"- Red-team analysis present: {'yes' if red_team_analysis else 'no'}\n"
                ),
            },
            {
                "title": "Root Cause Notes",
                "content": (
                    "Likely causes include one or more of:\n\n"
                    "1. Search engine anti-bot / verification page returned instead of result content.\n"
                    "2. Crawler unavailable or parsing failed for returned pages.\n"
                    "3. Upstream result objects had empty `snippet` and `content` fields.\n\n"
                    "The system intentionally avoids fabricating conclusions when evidence is missing."
                ),
            },
            {
                "title": "Conclusions",
                "content": (
                    f"For **{original_query}**, no defensible evidence-based conclusion can be drawn yet. "
                    "Any strong claim at this stage would be speculative and is intentionally omitted."
                ),
            },
            {
                "title": "Recovery Recommendations",
                "content": (
                    "1. Keep `SEARCH_PREFERRED_TOOL=baidu` and ensure search fallback remains enabled.\n"
                    "2. Verify network/proxy environment so search requests return real result pages.\n"
                    "3. If crawler is unstable, run with snippet-first mode and ensure parser fallbacks are active.\n"
                    "4. Re-run the same query after confirming at least a few retrieved snippets are non-empty.\n"
                ),
            },
        ]

        markdown = f"# Research Report: {original_query}\n\n"
        for section in sections:
            markdown += f"## {section['title']}\n\n{section['content']}\n\n"

        word_count = sum(len(section.get("content", "").split()) for section in sections)
        return {
            "title": f"Research Report: {original_query}",
            "original_query": original_query,
            "sections": sections,
            "word_count": word_count,
            "markdown": markdown,
            "generation_timestamp": datetime.now().isoformat(),
            "statistics": {
                "total_findings": len(findings),
                "synthesis_confidence": synthesis.get("overall_confidence", 0) if synthesis else 0,
                "sections_count": len(sections),
                "report_mode": "insufficient_data",
            },
        }

    def _generate_red_team_section(self, red_team_analysis: Dict[str, Any]) -> str:
        """Generate red team validation section."""
        if not red_team_analysis:
            return "No red team validation was performed."

        content = "### Red Team Analysis Overview\n\n"

        # Confidence comparison
        original_confidence = red_team_analysis.get("original_confidence", 0.7)
        revised_confidence = red_team_analysis.get("revised_confidence", 0.5)
        confidence_change = revised_confidence - original_confidence

        content += f"**Original Confidence:** {original_confidence:.0%}\n"
        content += f"**Revised Confidence:** {revised_confidence:.0%}\n"
        if confidence_change != 0:
            change_dir = "↓" if confidence_change < 0 else "↑"
            content += f"**Change:** {change_dir} {abs(confidence_change):.0%}\n"
        content += "\n"

        # Challenged findings
        challenged_findings = red_team_analysis.get("challenged_findings", [])
        if challenged_findings:
            content += "### Challenged Findings\n\n"
            content += f"The following **{len(challenged_findings)} findings** were identified for further review:\n\n"

            for i, challenge in enumerate(challenged_findings[:5], 1):
                severity = challenge.get("severity", "low")
                severity_emoji = "🔴" if severity == "high" else "🟡" if severity == "medium" else "🟢"
                content += f"**{i}. {challenge.get('topic', 'Unknown')}** {severity_emoji}\n\n"
                content += f"{challenge.get('original_content', '')[:150]}...\n\n"

                challenge_list = challenge.get("challenges", [])
                if challenge_list:
                    content += "**Challenges:**\n"
                    for c in challenge_list:
                        content += f"- {c.get('reason', '')}\n"
                content += "\n"

            if len(challenged_findings) > 5:
                content += f"*... and {len(challenged_findings) - 5} more challenged findings.*\n\n"

        # Detected biases
        detected_biases = red_team_analysis.get("detected_biases", [])
        if detected_biases:
            content += "### Potential Biases Detected\n\n"
            for i, bias in enumerate(detected_biases, 1):
                bias_type = bias.get("type", "unknown").replace("_", " ").title()
                content += f"**{i}. {bias_type}**\n\n"
                content += f"{bias.get('description', '')}\n\n"
                evidence = bias.get("evidence")
                if evidence:
                    content += f"*Evidence: {evidence}*\n\n"

        # Contradictions
        contradictions = red_team_analysis.get("contradictory_evidence", [])
        if contradictions:
            content += "### Contradictions Identified\n\n"
            for i, contradiction in enumerate(contradictions[:3], 1):
                content += f"**{i}. {contradiction.get('type', 'Contradiction').replace('_', ' ').title()}**\n\n"
                content += f"{contradiction.get('description', '')}\n\n"

        # Evidence gaps
        evidence_gaps = red_team_analysis.get("evidence_gaps", [])
        if evidence_gaps:
            content += "### Evidence Gaps\n\n"
            high_severity = [g for g in evidence_gaps if g.get("severity") == "high"]
            if high_severity:
                content += f"**High Priority Gaps ({len(high_severity)}):**\n\n"
                for gap in high_severity:
                    content += f"- {gap.get('description', '')}\n"
                content += "\n"

        # Counter search queries
        counter_queries = red_team_analysis.get("counter_search_queries", [])
        if counter_queries:
            content += "### Recommended Counter-Searches\n\n"
            content += "To validate these findings, consider the following searches:\n\n"
            for i, query in enumerate(counter_queries[:5], 1):
                content += f"**{i}.** `{query.get('query', '')}`\n"
                content += f"   *{query.get('purpose', '')}*\n\n"

        # Recommendations
        recommendations = red_team_analysis.get("recommendations", [])
        if recommendations:
            content += "### Red Team Recommendations\n\n"
            for i, rec in enumerate(recommendations, 1):
                content += f"{i}. {rec}\n\n"

        return content

    def _generate_conclusions(
        self,
        original_query: str,
        findings: List[ResearchFinding],
        synthesis: Dict[str, Any],
        red_team_analysis: Optional[Dict[str, Any]] = None,
        evidence_entries: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """Generate conclusions section."""
        content = "### Summary of Research\n\n"
        evidence_entries = evidence_entries or []

        if findings:
            content += f"This research investigated the query through analysis of **{len(findings)} distinct findings** "
            content += "drawn from multiple sources.\n\n"

        # Overall confidence - use red team revised if available
        if red_team_analysis:
            confidence = red_team_analysis.get("revised_confidence", 0)
            original_confidence = red_team_analysis.get("original_confidence", confidence)
            content += f"**Overall Research Confidence (Post-Red Team):** {confidence:.0%}\n"
            if original_confidence != confidence:
                content += f"*(Pre-red team: {original_confidence:.0%})*\n"
            content += "\n"
        elif synthesis:
            confidence = synthesis.get("overall_confidence", 0)
            content += f"**Overall Research Confidence:** {confidence:.0%}\n\n"
        else:
            confidence = 0
            content += "**Overall Research Confidence:** Not assessed\n\n"

        # Build a direct, evidence-bound conclusion block.
        conclusion_lines: List[str] = []

        if synthesis:
            for item in synthesis.get("key_findings", [])[:3]:
                statement = str(item.get("content", "") or "").strip()
                if statement:
                    conclusion_lines.append(statement)

        if not conclusion_lines and evidence_entries:
            for item in evidence_entries[:3]:
                snippet = str(item.get("snippet", "") or "").strip()
                title = str(item.get("title", "") or "").strip()
                if snippet:
                    conclusion_lines.append(f"{title}: {snippet[:180]}")

        content += "### Direct Conclusion\n\n"
        if conclusion_lines:
            content += (
                f"Based on the retrieved evidence for **{original_query}**, the most defensible "
                "conclusions are:\n\n"
            )
            for idx, line in enumerate(conclusion_lines, 1):
                content += f"{idx}. {line}\n\n"
        else:
            content += (
                f"No evidence-backed conclusion can be asserted for **{original_query}** "
                "because retrievable source content was insufficient.\n\n"
            )

        if confidence >= 0.8:
            content += "The research has produced highly confident findings with strong source support. "
            content += "The conclusions drawn are well-supported by credible evidence.\n\n"
        elif confidence >= 0.6:
            content += "The research has produced moderately confident findings. "
            content += "While there is supporting evidence, some gaps or uncertainties remain.\n\n"
        else:
            content += "The research has identified relevant information but with lower overall confidence. "
            content += "Significant gaps in knowledge or source limitations were encountered. "
            content += "Additional research would be beneficial.\n\n"

        # Key takeaways
        if synthesis:
            key_findings = synthesis.get("key_findings", [])
            if key_findings:
                content += "### Key Takeaways\n\n"
                for i, finding in enumerate(key_findings[:5], 1):
                    content += f"{i}. **{finding.get('topic', 'Finding')}**: "
                    content += f"{finding.get('content', '')[:200]}...\n\n"

        return content

    def _generate_recommendations(
        self,
        findings: List[ResearchFinding],
        synthesis: Dict[str, Any],
        red_team_analysis: Optional[Dict[str, Any]] = None
    ) -> str:
        """Generate recommendations section."""
        content = "Based on the research conducted, the following recommendations are provided:\n\n"

        recommendations = []

        # First add red team recommendations if available
        if red_team_analysis:
            red_team_recs = red_team_analysis.get("recommendations", [])
            for rec in red_team_recs:
                recommendations.append(rec)

        # Based on confidence level - use red team revised if available
        if red_team_analysis:
            confidence = red_team_analysis.get("revised_confidence", 0)
        else:
            confidence = synthesis.get("overall_confidence", 0) if synthesis else 0

        if confidence < 0.7 and not any("Additional Research" in r for r in recommendations):
            recommendations.append(
                "**Additional Research Recommended:** The current research has identified key areas, "
                "but additional investigation would strengthen confidence in the findings. "
                "Consider exploring the identified knowledge gaps in more depth."
            )

        # Based on gaps
        gaps = synthesis.get("knowledge_gaps", []) if synthesis else []
        if gaps and not any("Address Knowledge Gaps" in r for r in recommendations):
            recommendations.append(
                f"**Address Knowledge Gaps:** {len(gaps)} areas were identified where additional "
                "information would be valuable. Prioritize these gaps based on their relevance to the "
                "original research question."
            )

        # Based on conflicts
        conflicts = synthesis.get("conflicts", []) if synthesis else []
        if conflicts and not any("Resolve Conflicts" in r for r in recommendations):
            recommendations.append(
                f"**Resolve Conflicts:** {len(conflicts)} conflicts or contradictions were identified "
                "between sources. These should be investigated further to determine which information "
                "is most reliable."
            )

        # General recommendations (if not already added)
        if not any("Verify Critical Information" in r for r in recommendations):
            recommendations.append(
                "**Verify Critical Information:** For any high-stakes decisions based on this research, "
                "independently verify the most critical findings with authoritative sources."
            )

        if not any("Monitor for Updates" in r for r in recommendations):
            recommendations.append(
                "**Monitor for Updates:** Research on this topic may evolve. Consider setting up alerts or "
                "periodic reviews to stay current with new developments."
            )

        for i, rec in enumerate(recommendations, 1):
            content += f"{i}. {rec}\n\n"

        return content

    def _emit_progress(self, context: AgentContext, event: str, **payload):
        """Emit progress event if callback exists."""
        progress_callback = context.metadata.get("progress_callback")
        if not callable(progress_callback):
            return
        progress_payload = {
            "event": event,
            "timestamp": datetime.now().isoformat(),
            "agent": self.name,
            **payload,
        }
        try:
            progress_callback(progress_payload)
        except Exception:
            pass

    async def _translate_report(self, report: Dict[str, Any]) -> Dict[str, Any]:
        """
        Translate the report to Chinese and create a bilingual version.
        
        Args:
            report: Original report dictionary
            
        Returns:
            Updated report dictionary with translated versions
        """
        original_md = report.get("markdown", "")
        if not original_md:
            return report

        # Translation prompt
        prompt = f"""
Please translate the following research report into professional Chinese (zh-CN).
Preserve all Markdown formatting, structure, and citations.
Maintain a formal, objective, and academic tone suitable for a research report.

Report to translate:
---
{original_md}
"""
        
        try:
            # 1. Generate Chinese version
            chinese_md = await self._call_llm(
                prompt,
                system_prompt="You are a professional technical translator specializing in research reports. Translate to Chinese."
            )
            report["markdown_zh"] = chinese_md
            
            # 2. Generate Bilingual version (simple approach by joining)
            # A better approach would be to interleave sections, but joining is simpler and clearer
            bilingual_md = f"# Research Report / 研究报告 (Bilingual)\n\n"
            bilingual_md += f"## [EN] English Version\n\n{original_md}\n\n"
            bilingual_md += f"---\n\n## [ZH] 中文版本\n\n{chinese_md}"
            
            report["markdown_bilingual"] = bilingual_md
            
        except Exception as e:
            self.logger.error(f"Translation failed: {e}")
            
        return report

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Report writer typically completes the workflow."""
        # Report writer is usually the final step
        # Could handoff back to MasterAgent for review
        return None
