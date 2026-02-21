"""
Report Formatter - Enhanced report generation and formatting utilities.

This module provides tools for generating beautiful, well-structured research reports
with improved visual presentation, table of contents, and export capabilities.
"""

import re
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path


class ReportFormatter:
    """Enhanced report formatter with improved styling and structure."""

    # CSS styling for HTML reports
    HTML_CSS = """
    <style>
        * {
            box-sizing: border-box;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            line-height: 1.7;
            color: #1a1a2e;
            max-width: 900px;
            margin: 0 auto;
            padding: 2rem;
            background: linear-gradient(135deg, #f5f7fa 0%, #e9ecef 100%);
        }

        .report-wrapper {
            background: white;
            border-radius: 16px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.1);
            overflow: hidden;
        }

        .report-header {
            background: linear-gradient(135deg, #004E89 0%, #FF6B35 100%);
            color: white;
            padding: 3rem 2rem;
            text-align: center;
        }

        .report-header h1 {
            margin: 0 0 0.5rem 0;
            font-size: 2rem;
            font-weight: 700;
        }

        .report-meta {
            opacity: 0.9;
            font-size: 0.95rem;
            margin-top: 1rem;
        }

        .report-meta span {
            margin: 0 1rem;
        }

        .toc {
            background: #f8f9fa;
            padding: 1.5rem 2rem;
            border-bottom: 1px solid #e9ecef;
        }

        .toc h2 {
            font-size: 1.2rem;
            margin-top: 0;
            color: #004E89;
        }

        .toc ul {
            list-style: none;
            padding-left: 0;
            margin: 1rem 0 0 0;
        }

        .toc li {
            margin-bottom: 0.5rem;
        }

        .toc a {
            color: #004E89;
            text-decoration: none;
            transition: color 0.2s;
        }

        .toc a:hover {
            color: #FF6B35;
        }

        .toc .toc-level-1 {
            font-weight: 600;
        }

        .toc .toc-level-2 {
            padding-left: 1.5rem;
            font-size: 0.95rem;
        }

        .report-content {
            padding: 2.5rem 2rem;
        }

        .report-content h1 {
            color: #004E89;
            font-size: 1.8rem;
            margin-top: 0;
            padding-bottom: 0.75rem;
            border-bottom: 3px solid #FF6B35;
        }

        .report-content h2 {
            color: #004E89;
            font-size: 1.5rem;
            margin-top: 2.5rem;
            padding-left: 1rem;
            border-left: 4px solid #FF6B35;
        }

        .report-content h3 {
            color: #1a1a2e;
            font-size: 1.25rem;
            margin-top: 1.75rem;
        }

        .report-content p {
            margin-bottom: 1rem;
            text-align: justify;
        }

        .report-content ul, .report-content ol {
            padding-left: 1.75rem;
            margin-bottom: 1rem;
        }

        .report-content li {
            margin-bottom: 0.5rem;
        }

        .report-content blockquote {
            border-left: 4px solid #1AC8ED;
            background: #f0f7ff;
            padding: 1.25rem 1.5rem;
            margin: 1.5rem 0;
            border-radius: 0 8px 8px 0;
        }

        .report-content code {
            background: #f4f4f4;
            padding: 0.2rem 0.4rem;
            border-radius: 4px;
            font-family: 'Consolas', 'Monaco', monospace;
            font-size: 0.9em;
        }

        .report-content pre {
            background: #1e1e1e;
            color: #d4d4d4;
            padding: 1.25rem;
            border-radius: 8px;
            overflow-x: auto;
        }

        .report-content pre code {
            background: none;
            padding: 0;
            color: inherit;
        }

        .report-content table {
            width: 100%;
            border-collapse: collapse;
            margin: 1.5rem 0;
        }

        .report-content th, .report-content td {
            padding: 0.75rem 1rem;
            text-align: left;
            border: 1px solid #e9ecef;
        }

        .report-content th {
            background: #004E89;
            color: white;
            font-weight: 600;
        }

        .report-content tr:nth-child(even) {
            background: #f8f9fa;
        }

        .stat-boxes {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 1rem;
            margin: 2rem 0;
        }

        .stat-box {
            background: linear-gradient(135deg, #f5f7fa 0%, #e9ecef 100%);
            padding: 1.5rem;
            border-radius: 12px;
            text-align: center;
            border: 1px solid #dee2e6;
        }

        .stat-value {
            font-size: 2rem;
            font-weight: 700;
            color: #FF6B35;
        }

        .stat-label {
            font-size: 0.9rem;
            color: #6c757d;
            margin-top: 0.25rem;
        }

        .finding-high {
            background: #d4edda;
            border-left: 4px solid #06D6A0;
            padding: 1rem;
            border-radius: 0 8px 8px 0;
            margin: 1rem 0;
        }

        .finding-medium {
            background: #fff3cd;
            border-left: 4px solid #FFD166;
            padding: 1rem;
            border-radius: 0 8px 8px 0;
            margin: 1rem 0;
        }

        .finding-low {
            background: #f8d7da;
            border-left: 4px solid #EF476F;
            padding: 1rem;
            border-radius: 0 8px 8px 0;
            margin: 1rem 0;
        }

        .source-list {
            background: #f8f9fa;
            padding: 1.5rem;
            border-radius: 8px;
            margin: 1.5rem 0;
        }

        .source-list h4 {
            margin-top: 0;
            color: #004E89;
        }

        .source-item {
            padding: 0.75rem 0;
            border-bottom: 1px solid #dee2e6;
        }

        .source-item:last-child {
            border-bottom: none;
        }

        .confidence-bar {
            height: 12px;
            background: #e9ecef;
            border-radius: 6px;
            overflow: hidden;
            margin: 0.5rem 0;
        }

        .confidence-fill {
            height: 100%;
            background: linear-gradient(90deg, #06D6A0 0%, #FF6B35 100%);
            border-radius: 6px;
            transition: width 0.5s ease;
        }

        .report-footer {
            background: #f8f9fa;
            padding: 2rem;
            text-align: center;
            color: #6c757d;
            font-size: 0.9rem;
            border-top: 1px solid #e9ecef;
        }

        .report-footer .logo {
            font-weight: 700;
            color: #004E89;
            font-size: 1.2rem;
            margin-bottom: 0.5rem;
        }

        @media print {
            body {
                background: white;
                padding: 0;
            }

            .report-wrapper {
                box-shadow: none;
            }
        }
    </style>
    """

    @staticmethod
    def generate_table_of_contents(markdown: str) -> List[Dict[str, Any]]:
        """
        Extract table of contents from markdown content.

        Args:
            markdown: The markdown content to parse

        Returns:
            List of TOC items with level, title, and anchor
        """
        toc = []
        lines = markdown.split('\n')

        for line in lines:
            match = re.match(r'^(#{2,3})\s+(.+)$', line)
            if match:
                hashes, title = match.groups()
                level = len(hashes) - 1  # h2 -> level 1, h3 -> level 2

                # Create anchor
                anchor = title.lower()
                anchor = re.sub(r'[^\w\s-]', '', anchor)
                anchor = re.sub(r'[\s_]+', '-', anchor)
                anchor = anchor.strip('-')

                toc.append({
                    'level': level,
                    'title': title,
                    'anchor': anchor
                })

        return toc

    @staticmethod
    def add_anchor_links(markdown: str) -> str:
        """
        Add HTML anchor links to headings in markdown.

        Args:
            markdown: Original markdown content

        Returns:
            Markdown with anchor links added
        """
        lines = markdown.split('\n')
        result = []

        for line in lines:
            match = re.match(r'^(#{2,3})\s+(.+)$', line)
            if match:
                hashes, title = match.groups()

                # Create anchor
                anchor = title.lower()
                anchor = re.sub(r'[^\w\s-]', '', anchor)
                anchor = re.sub(r'[\s_]+', '-', anchor)
                anchor = anchor.strip('-')

                result.append(f'{line} <a id="{anchor}"></a>')
            else:
                result.append(line)

        return '\n'.join(result)

    @classmethod
    def to_html(
        cls,
        report_data: Dict[str, Any],
        include_toc: bool = True
    ) -> str:
        """
        Convert report data to styled HTML.

        Args:
            report_data: Report dictionary from ReportWriterAgent
            include_toc: Whether to include table of contents

        Returns:
            Styled HTML string
        """
        markdown = report_data.get('markdown', '')
        original_query = report_data.get('original_query', '')
        word_count = report_data.get('word_count', 0)
        statistics = report_data.get('statistics', {})
        generation_timestamp = report_data.get('generation_timestamp', datetime.now().isoformat())

        # Generate TOC
        toc = cls.generate_table_of_contents(markdown) if include_toc else []

        # Add anchor links
        markdown_with_anchors = cls.add_anchor_links(markdown)

        # Build HTML
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Research Report: {original_query[:50]}...</title>
    {cls.HTML_CSS}
</head>
<body>
    <div class="report-wrapper">
        <div class="report-header">
            <h1>📚 Research Report</h1>
            <p>{original_query}</p>
            <div class="report-meta">
                <span>📅 {datetime.fromisoformat(generation_timestamp).strftime('%Y-%m-%d %H:%M')}</span>
                <span>✏️ {word_count:,} words</span>
                <span>📑 {statistics.get('sections_count', 0)} sections</span>
            </div>
        </div>
"""

        # Table of Contents
        if toc:
            html += """
        <div class="toc">
            <h2>📋 Table of Contents</h2>
            <ul>
"""
            for item in toc:
                indent_class = f"toc-level-{item['level']}"
                html += f'                <li class="{indent_class}"><a href="#{item["anchor"]}">{item["title"]}</a></li>\n'

            html += """            </ul>
        </div>
"""

        # Statistics boxes
        html += """
        <div class="report-content">
            <div class="stat-boxes">
                <div class="stat-box">
                    <div class="stat-value">{}</div>
                    <div class="stat-label">Findings</div>
                </div>
                <div class="stat-box">
                    <div class="stat-value">{:.0%}</div>
                    <div class="stat-label">Confidence</div>
                </div>
                <div class="stat-box">
                    <div class="stat-value">{}</div>
                    <div class="stat-label">Sections</div>
                </div>
                <div class="stat-box">
                    <div class="stat-value">{:,}</div>
                    <div class="stat-label">Words</div>
                </div>
            </div>
""".format(
    statistics.get('total_findings', 0),
    statistics.get('synthesis_confidence', 0),
    statistics.get('sections_count', 0),
    word_count
)

        # Convert markdown to basic HTML (simple implementation)
        # In a real implementation, you'd use a proper markdown parser
        import markdown as md_parser
        try:
            content_html = md_parser.markdown(markdown_with_anchors, extensions=['extra', 'tables'])
        except ImportError:
            # Fallback if markdown library not available
            content_html = markdown_with_anchors.replace('\n', '<br>')

        html += f"""
            {content_html}
        </div>

        <div class="report-footer">
            <div class="logo">🐝 SwarmSearch</div>
            <p>Generated by SwarmSearch Multi-Agent Research System</p>
            <p>{datetime.fromisoformat(generation_timestamp).strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
    </div>
</body>
</html>
"""

        return html

    @staticmethod
    def to_pdf(html: str, output_path: str) -> bool:
        """
        Convert HTML to PDF (requires weasyprint or similar library).

        Args:
            html: HTML content
            output_path: Path to save PDF file

        Returns:
            Success boolean
        """
        try:
            from weasyprint import HTML
            HTML(string=html).write_pdf(output_path)
            return True
        except ImportError:
            print("weasyprint not available. Install with: pip install weasyprint")
            return False
        except Exception as e:
            print(f"PDF generation failed: {e}")
            return False

    @classmethod
    def save_report(
        cls,
        report_data: Dict[str, Any],
        output_dir: str = "reports",
        formats: List[str] = ["md", "html"]
    ) -> Dict[str, str]:
        """
        Save report in multiple formats.

        Args:
            report_data: Report dictionary
            output_dir: Directory to save files
            formats: List of formats to save ('md', 'html', 'pdf')

        Returns:
            Dictionary of format -> file path
        """
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        base_name = f"research_report_{timestamp}"

        saved_files = {}

        if "md" in formats:
            md_path = output_path / f"{base_name}.md"
            with open(md_path, 'w', encoding='utf-8') as f:
                f.write(report_data.get('markdown', ''))
            saved_files['md'] = str(md_path)

        if "html" in formats or "pdf" in formats:
            html_content = cls.to_html(report_data)
            html_path = output_path / f"{base_name}.html"
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            saved_files['html'] = str(html_path)

            if "pdf" in formats:
                pdf_path = output_path / f"{base_name}.pdf"
                if cls.to_pdf(html_content, str(pdf_path)):
                    saved_files['pdf'] = str(pdf_path)

        return saved_files
