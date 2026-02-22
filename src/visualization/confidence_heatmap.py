"""
置信度热力图可视化器 - 生成来源置信度热力图
"""
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime

from .data_models import SourceValidation, FindingConfidence

logger = logging.getLogger(__name__)


class ConfidenceHeatmapVisualizer:
    """
    置信度热力图可视化器 - 生成来源和发现的置信度热力图

    用法：
        visualizer = ConfidenceHeatmapVisualizer()
        html_content = visualizer.generate_html(source_validations, finding_confidences)
        visualizer.save_to_file(..., "confidence_heatmap.html")
    """

    def __init__(self):
        pass

    def generate_html(
        self,
        source_validations: List[SourceValidation],
        finding_confidences: List[FindingConfidence],
        output_file: Optional[str] = None
    ) -> str:
        """
        生成置信度热力图 HTML

        Args:
            source_validations: 来源验证列表
            finding_confidences: 研究发现列表
            output_file: 可选的输出文件路径

        Returns:
            HTML 字符串
        """
        sources_json = json.dumps([s.to_dict() for s in source_validations])
        findings_json = json.dumps([f.to_dict() for f in finding_confidences])

        # 构建来源热力图
        source_rows = []
        for i, source in enumerate(source_validations):
            color = self._get_confidence_color(source.credibility_score)
            source_rows.append(f"""
                <tr class="source-row" data-index="{i}">
                    <td class="source-title">
                        <div class="title-text">{self._escape_html(source.source_title)}</div>
                        <div class="source-url">{self._escape_html(source.source_url)}</div>
                    </td>
                    <td class="confidence-cell">
                        <div class="confidence-bar">
                            <div class="confidence-fill" style="width: {source.credibility_score * 100}%; background-color: {color};"></div>
                        </div>
                        <span class="confidence-value" style="color: {color};">{source.credibility_score:.2f}</span>
                    </td>
                    <td>{f'{source.domain_authority:.2f}' if source.domain_authority is not None else '-'}</td>
                    <td>{source.publication_date.strftime('%Y-%m-%d') if source.publication_date else '-'}</td>
                    <td>{source.cross_references}</td>
                    <td>{self._escape_html(source.fact_check_status or '-')}</td>
                </tr>
            """)

        # 构建发现热力图
        finding_rows = []
        for i, finding in enumerate(finding_confidences):
            color = self._get_confidence_color(finding.confidence_score)
            finding_rows.append(f"""
                <tr class="finding-row" data-index="{i}">
                    <td class="finding-statement">
                        {self._escape_html(finding.finding_statement)}
                    </td>
                    <td class="confidence-cell">
                        <div class="confidence-bar">
                            <div class="confidence-fill" style="width: {finding.confidence_score * 100}%; background-color: {color};"></div>
                        </div>
                        <span class="confidence-value" style="color: {color};">{finding.confidence_score:.2f}</span>
                    </td>
                    <td>
                        <span class="support-count">{len(finding.supporting_sources)}</span> /
                        <span class="contradict-count">{len(finding.contradicting_sources)}</span>
                    </td>
                    <td>{finding.validation_count}</td>
                    <td>{f'{finding.cross_validation_score:.2f}' if finding.cross_validation_score is not None else '-'}</td>
                    <td>{self._escape_html(finding.sentiment or '-')}</td>
                </tr>
            """)

        # 统计数据
        avg_source_conf = (
            sum(s.credibility_score for s in source_validations) / len(source_validations)
            if source_validations else 0
        )
        avg_finding_conf = (
            sum(f.confidence_score for f in finding_confidences) / len(finding_confidences)
            if finding_confidences else 0
        )

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>SwarmSearch 置信度热力图</title>
    <style>
        * {{ box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
            min-height: 100vh;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
        }}
        header {{
            background: white;
            padding: 25px 30px;
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.15);
            margin-bottom: 25px;
        }}
        h1 {{
            margin: 0 0 10px 0;
            color: #333;
            font-size: 28px;
        }}
        .stats {{
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
        }}
        .stat-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px 20px;
            border-radius: 10px;
            min-width: 150px;
        }}
        .stat-label {{ font-size: 13px; opacity: 0.9; }}
        .stat-value {{ font-size: 24px; font-weight: bold; margin-top: 5px; }}
        .tabs {{
            display: flex;
            gap: 5px;
            margin-bottom: 20px;
        }}
        .tab {{
            padding: 12px 25px;
            background: rgba(255,255,255,0.8);
            border: none;
            border-radius: 8px 8px 0 0;
            cursor: pointer;
            font-size: 15px;
            font-weight: 500;
        }}
        .tab.active {{
            background: white;
            color: #11998e;
        }}
        .tab-content {{
            background: white;
            padding: 25px;
            border-radius: 0 12px 12px 12px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.15);
        }}
        .tab-pane {{ display: none; }}
        .tab-pane.active {{ display: block; }}
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        th, td {{
            padding: 12px 15px;
            text-align: left;
            border-bottom: 1px solid #eee;
        }}
        th {{
            background: #f8f9fa;
            font-weight: 600;
            color: #555;
            position: sticky;
            top: 0;
        }}
        tr:hover {{ background: #f5f7fa; }}
        .source-title {{ max-width: 350px; }}
        .title-text {{ font-weight: 500; color: #333; }}
        .source-url {{
            font-size: 12px;
            color: #888;
            margin-top: 4px;
            word-break: break-all;
        }}
        .finding-statement {{
            max-width: 400px;
            line-height: 1.5;
        }}
        .confidence-cell {{
            min-width: 180px;
        }}
        .confidence-bar {{
            width: 100px;
            height: 12px;
            background: #eee;
            border-radius: 6px;
            display: inline-block;
            vertical-align: middle;
            overflow: hidden;
        }}
        .confidence-fill {{
            height: 100%;
            border-radius: 6px;
            transition: width 0.3s ease;
        }}
        .confidence-value {{
            display: inline-block;
            vertical-align: middle;
            margin-left: 10px;
            font-weight: bold;
            font-size: 16px;
            min-width: 45px;
        }}
        .support-count {{ color: #4caf50; font-weight: bold; }}
        .contradict-count {{ color: #f44336; font-weight: bold; }}
        .legend {{
            display: flex;
            gap: 20px;
            margin-top: 20px;
            padding: 15px;
            background: #f8f9fa;
            border-radius: 8px;
            flex-wrap: wrap;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .legend-color {{
            width: 30px;
            height: 12px;
            border-radius: 3px;
        }}
        .empty-state {{
            text-align: center;
            padding: 50px;
            color: #888;
        }}
        .empty-icon {{ font-size: 48px; margin-bottom: 15px; }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>置信度热力图</h1>
            <div class="stats">
                <div class="stat-card">
                    <div class="stat-label">来源数量</div>
                    <div class="stat-value">{len(source_validations)}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">平均来源置信度</div>
                    <div class="stat-value">{avg_source_conf:.2f}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">发现数量</div>
                    <div class="stat-value">{len(finding_confidences)}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">平均发现置信度</div>
                    <div class="stat-value">{avg_finding_conf:.2f}</div>
                </div>
            </div>
        </header>

        <div class="tabs">
            <button class="tab active" onclick="switchTab('sources')">来源置信度</button>
            <button class="tab" onclick="switchTab('findings')">发现置信度</button>
        </div>

        <div class="tab-content">
            <!-- 来源置信度 -->
            <div id="sources-tab" class="tab-pane active">
                <h2 style="margin-top: 0;">信息来源可信度分析</h2>
                {"".join(source_rows) if source_rows else f'''
                    <div class="empty-state">
                        <div class="empty-icon">📊</div>
                        <div>暂无来源验证数据</div>
                    </div>
                '''}

                <div class="legend">
                    <div class="legend-item">
                        <div class="legend-color" style="background: #f44336;"></div>
                        <span>低 (0.0 - 0.3)</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background: #ff9800;"></div>
                        <span>中 (0.3 - 0.6)</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background: #4caf50;"></div>
                        <span>高 (0.6 - 1.0)</span>
                    </div>
                </div>
            </div>

            <!-- 发现置信度 -->
            <div id="findings-tab" class="tab-pane">
                <h2 style="margin-top: 0;">研究发现置信度分析</h2>
                {"".join(finding_rows) if finding_rows else f'''
                    <div class="empty-state">
                        <div class="empty-icon">🔍</div>
                        <div>暂无研究发现数据</div>
                    </div>
                '''}

                <div class="legend">
                    <div class="legend-item">
                        <div class="legend-color" style="background: #f44336;"></div>
                        <span>低 (0.0 - 0.3)</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background: #ff9800;"></div>
                        <span>中 (0.3 - 0.6)</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background: #4caf50;"></div>
                        <span>高 (0.6 - 1.0)</span>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script>
        function switchTab(tabName) {{
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));

            event.target.classList.add('active');
            document.getElementById(tabName + '-tab').classList.add('active');
        }}
    </script>
</body>
</html>
        """

        if output_file:
            path = Path(output_file)
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(html)

        return html

    def _get_confidence_color(self, score: float) -> str:
        """
        根据置信度分数获取颜色

        0.0 - 0.3: 红色 (低可信度)
        0.3 - 0.6: 橙色 (中等可信度)
        0.6 - 1.0: 绿色 (高可信度)
        """
        if score < 0.3:
            # 红色渐变: #f44336 -> #ff9800
            return self._interpolate_color("#f44336", "#ff9800", score / 0.3)
        elif score < 0.6:
            # 橙色渐变: #ff9800 -> #cddc39
            return self._interpolate_color("#ff9800", "#cddc39", (score - 0.3) / 0.3)
        else:
            # 绿色渐变: #cddc39 -> #4caf50
            return self._interpolate_color("#cddc39", "#4caf50", (score - 0.6) / 0.4)

    def _interpolate_color(self, color1: str, color2: str, t: float) -> str:
        """在两个颜色之间插值"""
        t = max(0, min(1, t))

        # 解析 hex 颜色
        r1, g1, b1 = self._hex_to_rgb(color1)
        r2, g2, b2 = self._hex_to_rgb(color2)

        # 插值
        r = int(r1 + (r2 - r1) * t)
        g = int(g1 + (g2 - g1) * t)
        b = int(b1 + (b2 - b1) * t)

        return self._rgb_to_hex(r, g, b)

    def _hex_to_rgb(self, hex_color: str) -> tuple:
        """将 hex 转换为 RGB"""
        hex_color = hex_color.lstrip("#")
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

    def _rgb_to_hex(self, r: int, g: int, b: int) -> str:
        """将 RGB 转换为 hex"""
        return f"#{r:02x}{g:02x}{b:02x}"

    def _escape_html(self, text: str) -> str:
        """转义 HTML 特殊字符"""
        if not isinstance(text, str):
            text = str(text)
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") \
                   .replace('"', "&quot;").replace("'", "&#039;")

    def save_to_file(
        self,
        source_validations: List[SourceValidation],
        finding_confidences: List[FindingConfidence],
        file_path: str
    ) -> Path:
        """
        保存到文件

        Args:
            source_validations: 来源验证列表
            finding_confidences: 研究发现列表
            file_path: 输出文件路径

        Returns:
            Path 对象
        """
        path = Path(file_path)
        self.generate_html(source_validations, finding_confidences, str(path))
        return path

    def generate_json(
        self,
        source_validations: List[SourceValidation],
        finding_confidences: List[FindingConfidence]
    ) -> Dict[str, Any]:
        """生成 JSON 格式数据"""
        return {
            "source_validations": [s.to_dict() for s in source_validations],
            "finding_confidences": [f.to_dict() for f in finding_confidences]
        }
