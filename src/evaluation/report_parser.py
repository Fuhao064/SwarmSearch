"""Report parser for extracting structured data from SwarmSearch research reports."""

import re
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from urllib.parse import urlparse
from datetime import datetime
import json

from .metrics import ReportQualityMetrics, CitationFormat


@dataclass
class ResearchReport:
    """Structured representation of a research report."""

    title: str = ""
    original_query: str = ""
    markdown_content: str = ""
    sections: List[Dict[str, str]] = field(default_factory=list)
    citations: List[Dict[str, str]] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    word_count: int = 0
    generation_timestamp: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class ReportParser:
    """Parser for extracting structured data from SwarmSearch markdown reports."""

    # Section patterns
    SECTION_PATTERN = re.compile(r'^##\s+(.+)$', re.MULTILINE)
    SUBSECTION_PATTERN = re.compile(r'^###\s+(.+)$', re.MULTILINE)

    # Citation patterns
    APA_CITATION_PATTERN = re.compile(
        r'\(([A-Za-z]+(?:\s+&\s+[A-Za-z]+)?,\s*\d{4}(?:,\s*p\.\s*\d+)?)\)')
    MLA_CITATION_PATTERN = re.compile(
        r'\(([A-Za-z]+(?:\s+\d+)?)\)')
    URL_PATTERN = re.compile(
        r'https?://[^\s\)<>\]]+')
    MARKDOWN_LINK_PATTERN = re.compile(
        r'\[([^\]]+)\]\((https?://[^\)]+)\)')

    # Academic domain indicators
    ACADEMIC_DOMAINS = {
        'edu', 'ac.uk', 'ac.jp', 'ac.in', 'ac.cn', 'ac.kr', 'ac.au',
        'arxiv.org', 'nature.com', 'science.org', 'ieee.org', 'acm.org',
        'sciencedirect.com', 'springer.com', 'tandfonline.com', 'wiley.com',
        'pubmed.ncbi.nlm.nih.gov', 'ncbi.nlm.nih.gov', 'scholar.google.com',
    }

    def parse(self, markdown_content: str) -> ResearchReport:
        """Parse a markdown report into a structured ResearchReport object."""
        report = ResearchReport(
            markdown_content=markdown_content,
            word_count=self._count_words(markdown_content)
        )

        # Extract title
        report.title = self._extract_title(markdown_content)

        # Extract sections
        report.sections = self._extract_sections(markdown_content)

        # Extract sources/links
        report.sources = self._extract_sources(markdown_content)

        # Extract citations
        report.citations = self._extract_citations(markdown_content)

        # Try to extract original query from title
        if report.title.startswith("Research Report: "):
            report.original_query = report.title[len("Research Report: "):]

        return report

    def extract_quality_metrics(self, report: ResearchReport) -> ReportQualityMetrics:
        """Extract quality metrics from a parsed report."""
        metrics = ReportQualityMetrics(
            word_count=report.word_count
        )

        content = report.markdown_content
        sections = {s.get('title', '').lower(): s.get('content', '') for s in report.sections}

        # Check for structural sections
        metrics.has_executive_summary = any(
            'executive summary' in title or '摘要' in title for title in sections)
        metrics.has_introduction = any(
            'introduction' in title or '引言' in title or '介绍' in title for title in sections)
        metrics.has_analysis_section = any(
            'analysis' in title or '分析' in title or 'synthesis' in title or '综合' in title
            for title in sections)
        metrics.has_conclusion = any(
            'conclusion' in title or '结论' in title for title in sections)
        metrics.has_references = any(
            'reference' in title or 'references' in title or '参考文献' in title
            or '来源' in title or 'source' in title
            for title in sections)
        metrics.has_methodology_section = any(
            'method' in title or 'methodology' in title or '方法' in title
            for title in sections)

        metrics.section_count = len(report.sections)

        # Calculate structure score
        expected = 5  # summary, intro, analysis, conclusion, references
        actual = sum([
            metrics.has_executive_summary,
            metrics.has_introduction,
            metrics.has_analysis_section,
            metrics.has_conclusion,
            metrics.has_references,
        ])
        metrics.structure_score = actual / expected if expected > 0 else 0.0

        # Check citations
        metrics.citation_count = len(report.citations)
        metrics.has_proper_citations = metrics.citation_count > 0

        # Detect citation format
        if metrics.has_proper_citations:
            metrics.citation_format = self._detect_citation_format(content)

        # Extract sources and analyze domains
        metrics.technical_depth_score = self._assess_technical_depth(content)

        # Calculate academic rigor score (based on citations, methodology, technical depth)
        rigor_components = [
            0.4 * metrics.has_proper_citations,
            0.3 * metrics.has_methodology_section,
            0.3 * metrics.technical_depth_score,
        ]
        metrics.academic_rigor_score = sum(rigor_components)

        # Factual accuracy (inferred from source quality)
        academic_ratio = self._calculate_academic_source_ratio(report.sources)
        metrics.verified_claims_ratio = academic_ratio
        metrics.factual_accuracy_score = 0.5 + 0.5 * academic_ratio  # Base score + academic boost

        # Readability (simple proxy: word count per section)
        if metrics.section_count > 0:
            avg_section_words = metrics.word_count / metrics.section_count
            # Optimal range: 200-800 words per section
            if 200 <= avg_section_words <= 800:
                metrics.readability_score = 1.0
            elif 100 <= avg_section_words <= 1200:
                metrics.readability_score = 0.7
            else:
                metrics.readability_score = 0.4
        else:
            metrics.readability_score = 0.5

        return metrics

    def _extract_title(self, content: str) -> str:
        """Extract report title from markdown."""
        h1_pattern = re.compile(r'^#\s+(.+)$', re.MULTILINE)
        match = h1_pattern.search(content)
        if match:
            return match.group(1).strip()
        return "Untitled Research Report"

    def _extract_sections(self, content: str) -> List[Dict[str, str]]:
        """Extract sections with their content."""
        sections = []
        lines = content.split('\n')

        current_title = None
        current_content = []

        for line in lines:
            section_match = self.SECTION_PATTERN.match(line)
            if section_match:
                if current_title is not None:
                    sections.append({
                        'title': current_title,
                        'content': '\n'.join(current_content).strip()
                    })
                current_title = section_match.group(1).strip()
                current_content = []
            elif current_title is not None:
                current_content.append(line)

        # Add last section
        if current_title is not None:
            sections.append({
                'title': current_title,
                'content': '\n'.join(current_content).strip()
            })

        return sections

    def _extract_sources(self, content: str) -> List[str]:
        """Extract all source URLs from the report."""
        sources = []

        # Extract markdown links
        for match in self.MARKDOWN_LINK_PATTERN.finditer(content):
            url = match.group(2)
            if url not in sources:
                sources.append(url)

        # Extract plain URLs
        for match in self.URL_PATTERN.finditer(content):
            url = match.group(0)
            # Remove trailing punctuation
            url = re.sub(r'[.,;)\]]+$', '', url)
            if url not in sources:
                sources.append(url)

        return sources

    def _extract_citations(self, content: str) -> List[Dict[str, str]]:
        """Extract citations from the report content."""
        citations = []

        # APA citations
        for match in self.APA_CITATION_PATTERN.finditer(content):
            citations.append({
                'text': match.group(1),
                'format': 'apa',
                'position': match.start()
            })

        # MLA citations
        for match in self.MLA_CITATION_PATTERN.finditer(content):
            citations.append({
                'text': match.group(1),
                'format': 'mla',
                'position': match.start()
            })

        # URL citations
        for match in self.MARKDOWN_LINK_PATTERN.finditer(content):
            citations.append({
                'text': match.group(1),
                'url': match.group(2),
                'format': 'url',
                'position': match.start()
            })

        return citations

    def _detect_citation_format(self, content: str) -> Optional[CitationFormat]:
        """Detect which citation format is used."""
        apa_count = len(list(self.APA_CITATION_PATTERN.finditer(content)))
        mla_count = len(list(self.MLA_CITATION_PATTERN.finditer(content)))

        if apa_count > mla_count and apa_count > 0:
            return CitationFormat.APA
        elif mla_count > apa_count and mla_count > 0:
            return CitationFormat.MLA
        return None

    def _assess_technical_depth(self, content: str) -> float:
        """Assess technical depth based on keyword analysis."""
        # Technical indicators for academic content
        technical_keywords = [
            'algorithm', 'architecture', 'methodology', 'experiment', 'evaluation',
            'hypothesis', 'statistical', 'significance', 'validation', 'benchmark',
            'baseline', 'comparative', 'analysis', 'framework', 'model', 'theory',
            '方法', '算法', '架构', '实验', '评估', '假设', '统计', '验证', '基准',
            'transformer', 'attention', 'neural', 'network', 'embedding', 'token',
            'pre-trained', 'fine-tuning', 'inference', 'optimization', 'gradient',
        ]

        content_lower = content.lower()
        found = sum(1 for kw in technical_keywords if kw in content_lower)

        # Scale: 0-1 based on number of technical terms found
        if found >= 20:
            return 1.0
        elif found >= 10:
            return 0.7
        elif found >= 5:
            return 0.5
        else:
            return 0.3

    def _calculate_academic_source_ratio(self, sources: List[str]) -> float:
        """Calculate ratio of academic sources."""
        if not sources:
            return 0.0

        academic_count = 0
        for url in sources:
            try:
                domain = urlparse(url).netloc.lower()
                if domain.startswith('www.'):
                    domain = domain[4:]
                # Check if domain or any subdomain matches academic domains
                for acad_domain in self.ACADEMIC_DOMAINS:
                    if domain == acad_domain or domain.endswith('.' + acad_domain):
                        academic_count += 1
                        break
            except Exception:
                continue

        return academic_count / len(sources)

    def _count_words(self, content: str) -> int:
        """Count words in content (handles Chinese and English)."""
        # Simple word count: split on whitespace for English, count chars for Chinese
        # This is a rough approximation
        words = content.split()
        english_words = len([w for w in words if re.match(r'^[a-zA-Z]', w)])
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', content))
        # Approximate: 1 Chinese char ≈ 0.5 English words
        return english_words + (chinese_chars // 2)
