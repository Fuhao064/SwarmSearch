"""
整合式 HTML 仪表板生成器
"""
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

from .data_models import VisualizationData
from .research_path import ResearchPathVisualizer
from .chain_of_thought import ChainOfThoughtVisualizer
from .confidence_heatmap import ConfidenceHeatmapVisualizer

logger = logging.getLogger(__name__)


class HTMLDashboardGenerator:
    """
    整合式 HTML 仪表板生成器

    将所有可视化整合到一个单一的仪表板中。

    用法：
        generator = HTMLDashboardGenerator()
        html_content = generator.generate_dashboard(visualization_data)
        generator.save_to_file(visualization_data, "dashboard.html")
    """

    def __init__(self):
        self.path_viz = ResearchPathVisualizer()
        self.cot_viz = ChainOfThoughtVisualizer()
        self.heatmap_viz = ConfidenceHeatmapVisualizer()

    def generate_dashboard(
        self,
        data: VisualizationData,
        output_file: Optional[str] = None
    ) -> str:
        """
        生成完整的仪表板 HTML

        Args:
            data: 可视化数据
            output_file: 可选的输出文件路径

        Returns:
            HTML 字符串
        """
        # 构建统计数据
        total_sources = len(data.source_validations)
        total_findings = len(data.finding_confidences)
        total_steps = len(data.chain_of_thought.steps)
        total_nodes = len(data.research_path.nodes)

        avg_source_conf = (
            sum(s.credibility_score for s in data.source_validations) / total_sources
            if total_sources > 0 else 0
        )
        avg_finding_conf = (
            sum(f.confidence_score for f in data.finding_confidences) / total_findings
            if total_findings > 0 else 0
        )

        # 生成各个部分的 HTML
        research_path_html = self._generate_embedded_graph(data)
        chain_of_thought_html = self._generate_embedded_cot(data)
        heatmap_html = self._generate_embedded_heatmap(data)

        # 构建时间戳
        created_at = data.created_at.strftime("%Y-%m-%d %H:%M:%S") if data.created_at else "N/A"
        start_time = data.research_path.start_time.strftime("%H:%M:%S") if data.research_path.start_time else "N/A"
        end_time = data.research_path.end_time.strftime("%H:%M:%S") if data.research_path.end_time else "N/A"

        # 计算持续时间
        duration = ""
        if data.research_path.start_time and data.research_path.end_time:
            delta = data.research_path.end_time - data.research_path.start_time
            duration = f"{delta.total_seconds():.1f}秒"

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SwarmSearch 研究仪表板</title>
    <style>
        * {{ box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            margin: 0;
            padding: 0;
            background: #f0f2f5;
        }}
        /* 顶部导航栏 */
        .navbar {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px 30px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .navbar h1 {{ margin: 0; font-size: 22px; }}
        .navbar .subtitle {{ font-size: 14px; opacity: 0.9; }}
        .navbar .timestamp {{ font-size: 13px; opacity: 0.8; }}
        /* 主容器 */
        .container {{ max-width: 1400px; margin: 0 auto; padding: 20px; }}
        /* 查询摘要卡片 */
        .query-card {{
            background: white;
            border-radius: 12px;
            padding: 25px;
            margin-bottom: 25px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.05);
        }}
        .query-text {{
            font-size: 18px;
            color: #333;
            line-height: 1.6;
            margin-bottom: 20px;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
        }}
        .stat-box {{
            background: linear-gradient(135deg, #667eea20 0%, #764ba220 100%);
            padding: 15px;
            border-radius: 10px;
            text-align: center;
        }}
        .stat-value {{
            font-size: 28px;
            font-weight: bold;
            color: #667eea;
        }}
        .stat-label {{
            font-size: 13px;
            color: #666;
            margin-top: 5px;
        }}
        .stat-box.high .stat-value {{ color: #4caf50; }}
        .stat-box.med .stat-value {{ color: #ff9800; }}
        /* 选项卡 */
        .tabs {{
            display: flex;
            gap: 5px;
            margin-bottom: 0;
            background: white;
            padding: 10px 20px 0;
            border-radius: 12px 12px 0 0;
        }}
        .tab {{
            padding: 12px 25px;
            background: #f5f7fa;
            border: none;
            border-radius: 8px 8px 0 0;
            cursor: pointer;
            font-size: 15px;
            font-weight: 500;
            color: #666;
            transition: all 0.2s;
        }}
        .tab:hover {{ background: #e8eaf6; }}
        .tab.active {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }}
        /* 选项卡内容 */
        .tab-content {{
            background: white;
            padding: 25px;
            border-radius: 0 12px 12px 12px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.05);
            min-height: 600px;
        }}
        .tab-pane {{ display: none; }}
        .tab-pane.active {{ display: block; }}
        /* 嵌入框架 */
        .embedded-frame {{
            width: 100%;
            height: 700px;
            border: 1px solid #eee;
            border-radius: 8px;
        }}
        /* 页脚 */
        .footer {{
            text-align: center;
            padding: 25px;
            color: #888;
            font-size: 13px;
        }}
    </style>
</head>
<body>
    <div class="navbar">
        <div>
            <h1>🐝 SwarmSearch 研究仪表板</h1>
            <div class="subtitle">多代理深度研究系统可视化</div>
        </div>
        <div class="timestamp">生成时间: {created_at}</div>
    </div>

    <div class="container">
        <div class="query-card">
            <div class="query-text">
                <strong>研究查询:</strong> {self._escape_html(data.query or "N/A")}
            </div>
            <div class="stats-grid">
                <div class="stat-box">
                    <div class="stat-value">{total_nodes}</div>
                    <div class="stat-label">路径节点</div>
                </div>
                <div class="stat-box">
                    <div class="stat-value">{total_steps}</div>
                    <div class="stat-label">思维步数</div>
                </div>
                <div class="stat-box">
                    <div class="stat-value">{total_sources}</div>
                    <div class="stat-label">信息来源</div>
                </div>
                <div class="stat-box">
                    <div class="stat-value">{total_findings}</div>
                    <div class="stat-label">研究发现</div>
                </div>
                <div class="stat-box {'high' if avg_source_conf >= 0.6 else 'med' if avg_source_conf >= 0.3 else ''}">
                    <div class="stat-value">{avg_source_conf:.2f}</div>
                    <div class="stat-label">平均来源置信度</div>
                </div>
                <div class="stat-box {'high' if avg_finding_conf >= 0.6 else 'med' if avg_finding_conf >= 0.3 else ''}">
                    <div class="stat-value">{avg_finding_conf:.2f}</div>
                    <div class="stat-label">平均发现置信度</div>
                </div>
                <div class="stat-box">
                    <div class="stat-value">{start_time}</div>
                    <div class="stat-label">开始时间</div>
                </div>
                <div class="stat-box">
                    <div class="stat-value">{duration or end_time}</div>
                    <div class="stat-label">{ '持续时间' if duration else '结束时间' }</div>
                </div>
            </div>
        </div>

        <div class="tabs">
            <button class="tab active" onclick="switchTab('path')">研究路径图</button>
            <button class="tab" onclick="switchTab('thought')">思维链</button>
            <button class="tab" onclick="switchTab('confidence')">置信度热力图</button>
        </div>

        <div class="tab-content">
            <div id="path-tab" class="tab-pane active">
                {research_path_html}
            </div>
            <div id="thought-tab" class="tab-pane">
                {chain_of_thought_html}
            </div>
            <div id="confidence-tab" class="tab-pane">
                {heatmap_html}
            </div>
        </div>

        <div class="footer">
            SwarmSearch v1.0 - 由 AI 蜂群代理提供支持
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

    def _generate_embedded_graph(self, data: VisualizationData) -> str:
        """生成嵌入的研究路径图"""
        if len(data.research_path.nodes) == 0:
            return """
            <div style="text-align: center; padding: 80px; color: #888;">
                <div style="font-size: 48px; margin-bottom: 15px;">📊</div>
                <div>暂无研究路径数据</div>
            </div>
            """

        # 直接生成简化的嵌入版本，不使用 iframe
        return self._generate_simple_path_view(data)

    def _generate_simple_path_view(self, data: VisualizationData) -> str:
        """生成简化的路径视图"""
        nodes_html = []
        for node in data.research_path.nodes:
            color = self._get_node_color(node.node_type.name.lower() if hasattr(node.node_type, 'name') else str(node.node_type))
            shape_icon = self._get_node_icon(node.node_type.name.lower() if hasattr(node.node_type, 'name') else str(node.node_type))
            conf_badge = f'<span class="node-conf" style="background: {color};">{node.confidence:.2f}</span>' if node.confidence is not None else ''

            nodes_html.append(f"""
                <div class="mini-node" style="border-left-color: {color};">
                    <span class="node-icon">{shape_icon}</span>
                    <span class="node-label">{self._escape_html(node.label)}</span>
                    {conf_badge}
                </div>
            """)

        return f"""
            <style>
                .path-container {{ display: flex; flex-direction: column; gap: 10px; }}
                .mini-node {{
                    display: flex;
                    align-items: center;
                    gap: 12px;
                    padding: 12px 15px;
                    background: #f8f9fa;
                    border-radius: 8px;
                    border-left: 4px solid #667eea;
                }}
                .node-icon {{ font-size: 20px; }}
                .node-label {{ flex: 1; }}
                .node-conf {{
                    color: white;
                    padding: 3px 10px;
                    border-radius: 12px;
                    font-size: 12px;
                    font-weight: bold;
                }}
            </style>
            <div style="margin-bottom: 15px;">
                <p style="color: #666;">（完整交互式图表请单独导出 research_path.html）</p>
            </div>
            <div class="path-container">
                {"".join(nodes_html)}
            </div>
        """

    def _generate_embedded_cot(self, data: VisualizationData) -> str:
        """生成嵌入的思维链"""
        if len(data.chain_of_thought.steps) == 0:
            return """
            <div style="text-align: center; padding: 80px; color: #888;">
                <div style="font-size: 48px; margin-bottom: 15px;">💭</div>
                <div>暂无思维链数据</div>
            </div>
            """

        # 重用 ChainOfThoughtVisualizer 的简化版本
        return self.cot_viz.generate_html(data.chain_of_thought)

    def _generate_embedded_heatmap(self, data: VisualizationData) -> str:
        """生成嵌入的热力图"""
        return self.heatmap_viz.generate_html(data.source_validations, data.finding_confidences)

    def _get_node_color(self, node_type: str) -> str:
        """获取节点颜色"""
        colors = {
            "agent": "#4287f5",
            "query": "#32a852",
            "subquery": "#57c984",
            "search": "#f5a142",
            "source": "#f54242",
            "finding": "#9b42f5",
            "synthesis": "#f542d7",
            "report": "#42f5e9"
        }
        return colors.get(node_type, "#888888")

    def _get_node_icon(self, node_type: str) -> str:
        """获取节点图标"""
        icons = {
            "agent": "🤖",
            "query": "❓",
            "subquery": "🔍",
            "search": "🌐",
            "source": "📄",
            "finding": "💡",
            "synthesis": "🔗",
            "report": "📋"
        }
        return icons.get(node_type, "📌")

    def _escape_html(self, text: str) -> str:
        """转义 HTML 特殊字符"""
        if not isinstance(text, str):
            text = str(text)
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") \
                   .replace('"', "&quot;").replace("'", "&#039;")

    def save_to_file(self, data: VisualizationData, file_path: str) -> Path:
        """
        保存仪表板到文件

        Args:
            data: 可视化数据
            file_path: 输出文件路径

        Returns:
            Path 对象
        """
        path = Path(file_path)
        self.generate_dashboard(data, str(path))
        return path

    def save_all_files(
        self,
        data: VisualizationData,
        output_dir: str,
        prefix: Optional[str] = None
    ) -> Dict[str, Path]:
        """
        保存所有可视化文件到目录

        Args:
            data: 可视化数据
            output_dir: 输出目录
            prefix: 可选的文件名前缀

        Returns:
            文件名到 Path 的字典
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        if prefix is None:
            prefix = datetime.now().strftime("%Y%m%d_%H%M%S")

        files = {}

        # 保存整合仪表板
        dashboard_path = output_path / f"{prefix}_dashboard.html"
        self.save_to_file(data, str(dashboard_path))
        files["dashboard"] = dashboard_path

        # 保存研究路径图
        path_path = output_path / f"{prefix}_research_path.html"
        self.path_viz.save_to_file(data.research_path, str(path_path))
        files["research_path"] = path_path

        # 保存思维链
        cot_path = output_path / f"{prefix}_chain_of_thought.html"
        self.cot_viz.save_to_file(data.chain_of_thought, str(cot_path))
        files["chain_of_thought"] = cot_path

        # 保存置信度热力图
        heatmap_path = output_path / f"{prefix}_confidence_heatmap.html"
        self.heatmap_viz.save_to_file(
            data.source_validations,
            data.finding_confidences,
            str(heatmap_path)
        )
        files["confidence_heatmap"] = heatmap_path

        # 保存 JSON 数据
        json_path = output_path / f"{prefix}_visualization_data.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data.to_dict(), f, indent=2, ensure_ascii=False)
        files["json_data"] = json_path

        return files
