"""
思维链可视化器 - 生成思维链时间线 HTML
"""
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

from .data_models import ChainOfThought, ThoughtType

logger = logging.getLogger(__name__)


class ChainOfThoughtVisualizer:
    """
    思维链可视化器 - 生成交互式思维链时间线

    用法：
        visualizer = ChainOfThoughtVisualizer()
        html_content = visualizer.generate_html(chain_of_thought)
        visualizer.save_to_file(chain_of_thought, "chain_of_thought.html")
    """

    # 思维类型颜色
    THOUGHT_COLORS = {
        ThoughtType.ANALYSIS: "#2196f3",
        ThoughtType.DECISION: "#4caf50",
        ThoughtType.OBSERVATION: "#ff9800",
        ThoughtType.REASONING: "#9c27b0",
        ThoughtType.CONCLUSION: "#f44336"
    }

    # 思维类型标签
    THOUGHT_LABELS = {
        ThoughtType.ANALYSIS: "分析",
        ThoughtType.DECISION: "决策",
        ThoughtType.OBSERVATION: "观察",
        ThoughtType.REASONING: "推理",
        ThoughtType.CONCLUSION: "结论"
    }

    def generate_html(self, chain: ChainOfThought, output_file: Optional[str] = None) -> str:
        """
        生成思维链 HTML

        Args:
            chain: 思维链数据
            output_file: 可选的输出文件路径

        Returns:
            HTML 字符串
        """
        steps_json = json.dumps([s.to_dict() for s in chain.steps])

        # 按代理分组
        agent_groups = {}
        for step in chain.steps:
            if step.agent_name not in agent_groups:
                agent_groups[step.agent_name] = []
            agent_groups[step.agent_name].append(step)

        agent_groups_json = json.dumps({
            k: [s.to_dict() for s in v] for k, v in agent_groups.items()
        })

        # 构建时间线 HTML
        timeline_items = []
        for i, step in enumerate(chain.steps):
            color = self.THOUGHT_COLORS.get(step.thought_type, "#666666")
            label = self.THOUGHT_LABELS.get(step.thought_type, "未知")
            agent_bg = self._get_agent_color(step.agent_name)

            timeline_items.append(f"""
                <div class="timeline-item" data-step="{i}">
                    <div class="timeline-marker" style="background-color: {color};"></div>
                    <div class="timeline-content">
                        <div class="timeline-header">
                            <span class="step-badge" style="background-color: {color};">#{step.step_number}</span>
                            <span class="thought-type" style="background-color: {color}; color: white;">{label}</span>
                            <span class="agent-badge" style="background-color: {agent_bg};">{step.agent_name}</span>
                            <span class="timestamp">{step.timestamp.strftime('%H:%M:%S.%f')[:-3]}</span>
                        </div>
                        <div class="thought-content">{self._escape_html(step.content)}</div>
                        {self._generate_details_section(step)}
                    </div>
                </div>
            """)

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>SwarmSearch 思维链可视化</title>
    <style>
        * {{ box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
        }}
        .container {{
            max-width: 1000px;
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
        .stat-item {{
            background: #f5f7fa;
            padding: 10px 15px;
            border-radius: 8px;
            font-size: 14px;
        }}
        .stat-label {{ color: #666; }}
        .stat-value {{ font-weight: bold; color: #667eea; margin-left: 5px; }}
        .controls {{
            background: white;
            padding: 15px 20px;
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.15);
            margin-bottom: 20px;
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            align-items: center;
        }}
        .filter-group {{ display: flex; gap: 10px; align-items: center; }}
        .filter-label {{ font-weight: 500; color: #555; }}
        select, button {{
            padding: 8px 15px;
            border: 1px solid #ddd;
            border-radius: 6px;
            font-size: 14px;
            cursor: pointer;
        }}
        button {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
        }}
        button:hover {{ opacity: 0.9; }}
        .timeline {{
            background: white;
            padding: 30px;
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.15);
        }}
        .timeline-item {{
            display: flex;
            gap: 20px;
            margin-bottom: 30px;
            position: relative;
        }}
        .timeline-item:not(:last-child)::after {{
            content: '';
            position: absolute;
            left: 14px;
            top: 35px;
            bottom: -30px;
            width: 2px;
            background: linear-gradient(180deg, #667eea 0%, #764ba2 100%);
        }}
        .timeline-marker {{
            width: 30px;
            height: 30px;
            border-radius: 50%;
            flex-shrink: 0;
            border: 3px solid white;
            box-shadow: 0 2px 8px rgba(0,0,0,0.2);
            z-index: 1;
        }}
        .timeline-content {{
            flex: 1;
            background: #f8f9fa;
            padding: 15px 20px;
            border-radius: 10px;
            border-left: 4px solid #667eea;
        }}
        .timeline-header {{
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
            align-items: center;
            margin-bottom: 10px;
        }}
        .step-badge {{
            color: white;
            padding: 3px 10px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: bold;
        }}
        .thought-type {{
            padding: 3px 10px;
            border-radius: 12px;
            font-size: 12px;
        }}
        .agent-badge {{
            color: white;
            padding: 3px 10px;
            border-radius: 12px;
            font-size: 12px;
        }}
        .timestamp {{
            color: #888;
            font-size: 12px;
            margin-left: auto;
        }}
        .thought-content {{
            color: #333;
            line-height: 1.6;
        }}
        .details-section {{
            margin-top: 12px;
            border-top: 1px solid #ddd;
            padding-top: 12px;
        }}
        .details-toggle {{
            color: #667eea;
            cursor: pointer;
            font-size: 13px;
            font-weight: 500;
        }}
        .details-content {{
            display: none;
            margin-top: 10px;
        }}
        .details-content.show {{ display: block; }}
        .detail-row {{
            display: flex;
            gap: 10px;
            margin-bottom: 8px;
        }}
        .detail-label {{
            font-weight: 500;
            color: #555;
            min-width: 80px;
        }}
        .detail-value {{
            color: #333;
            background: white;
            padding: 5px 10px;
            border-radius: 4px;
            flex: 1;
            font-family: monospace;
            font-size: 13px;
        }}
        pre {{
            margin: 0;
            white-space: pre-wrap;
            word-break: break-all;
        }}
        .legend {{
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            margin-top: 20px;
            padding: 15px;
            background: #f5f7fa;
            border-radius: 8px;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .legend-color {{
            width: 16px;
            height: 16px;
            border-radius: 50%;
        }}
        .hidden {{ display: none !important; }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>思维链可视化</h1>
            <div class="stats">
                <div class="stat-item">
                    <span class="stat-label">总步数:</span>
                    <span class="stat-value">{len(chain.steps)}</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">代理数:</span>
                    <span class="stat-value">{len(agent_groups)}</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">开始时间:</span>
                    <span class="stat-value">{chain.start_time.strftime('%H:%M:%S') if chain.start_time else 'N/A'}</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">结束时间:</span>
                    <span class="stat-value">{chain.end_time.strftime('%H:%M:%S') if chain.end_time else 'N/A'}</span>
                </div>
            </div>
        </header>

        <div class="controls">
            <div class="filter-group">
                <span class="filter-label">代理筛选:</span>
                <select id="agentFilter">
                    <option value="all">全部代理</option>
                    {''.join(f'<option value="{self._escape_html(name)}">{self._escape_html(name)}</option>' for name in agent_groups.keys())}
                </select>
            </div>
            <div class="filter-group">
                <span class="filter-label">类型筛选:</span>
                <select id="typeFilter">
                    <option value="all">全部类型</option>
                    {''.join(f'<option value="{t.name.lower()}">{self.THOUGHT_LABELS[t]}</option>' for t in ThoughtType)}
                </select>
            </div>
            <button onclick="expandAll()">展开全部</button>
            <button onclick="collapseAll()">收起全部</button>
        </div>

        <div class="timeline">
            {"".join(timeline_items)}
        </div>

        <div class="legend">
            {''.join(f'''
                <div class="legend-item">
                    <div class="legend-color" style="background-color: {self.THOUGHT_COLORS[t]};"></div>
                    <span>{self.THOUGHT_LABELS[t]}</span>
                </div>
            ''' for t in ThoughtType)}
        </div>
    </div>

    <script>
        const stepsData = {steps_json};

        function toggleDetails(element) {{
            const details = element.nextElementSibling;
            details.classList.toggle('show');
            element.textContent = details.classList.contains('show') ? '收起详情 ▲' : '查看详情 ▼';
        }}

        function expandAll() {{
            document.querySelectorAll('.details-content').forEach(el => el.classList.add('show'));
            document.querySelectorAll('.details-toggle').forEach(el => el.textContent = '收起详情 ▲');
        }}

        function collapseAll() {{
            document.querySelectorAll('.details-content').forEach(el => el.classList.remove('show'));
            document.querySelectorAll('.details-toggle').forEach(el => el.textContent = '查看详情 ▼');
        }}

        document.getElementById('agentFilter').addEventListener('change', applyFilters);
        document.getElementById('typeFilter').addEventListener('change', applyFilters);

        function applyFilters() {{
            const agentFilter = document.getElementById('agentFilter').value;
            const typeFilter = document.getElementById('typeFilter').value;

            document.querySelectorAll('.timeline-item').forEach(item => {{
                const stepIndex = parseInt(item.dataset.step);
                const step = stepsData[stepIndex];

                const agentMatch = agentFilter === 'all' || step.agent_name === agentFilter;
                const typeMatch = typeFilter === 'all' || step.thought_type === typeFilter;

                if (agentMatch && typeMatch) {{
                    item.classList.remove('hidden');
                }} else {{
                    item.classList.add('hidden');
                }}
            }});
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

    def _generate_details_section(self, step) -> str:
        """生成详细信息部分"""
        parts = []

        has_details = step.reasoning or step.input_data or step.output_data or step.metadata
        if not has_details:
            return ""

        parts.append('<div class="details-section">')
        parts.append('<div class="details-toggle" onclick="toggleDetails(this)">查看详情 ▼</div>')
        parts.append('<div class="details-content">')

        if step.reasoning:
            parts.append(f"""
                <div class="detail-row">
                    <span class="detail-label">推理:</span>
                    <span class="detail-value">{self._escape_html(step.reasoning)}</span>
                </div>
            """)

        if step.input_data:
            parts.append(f"""
                <div class="detail-row">
                    <span class="detail-label">输入:</span>
                    <span class="detail-value"><pre>{json.dumps(step.input_data, indent=2, ensure_ascii=False)}</pre></span>
                </div>
            """)

        if step.output_data:
            parts.append(f"""
                <div class="detail-row">
                    <span class="detail-label">输出:</span>
                    <span class="detail-value"><pre>{json.dumps(step.output_data, indent=2, ensure_ascii=False)}</pre></span>
                </div>
            """)

        if step.metadata:
            parts.append(f"""
                <div class="detail-row">
                    <span class="detail-label">元数据:</span>
                    <span class="detail-value"><pre>{json.dumps(step.metadata, indent=2, ensure_ascii=False)}</pre></span>
                </div>
            """)

        parts.append('</div></div>')
        return "".join(parts)

    def _get_agent_color(self, agent_name: str) -> str:
        """根据代理名称生成颜色"""
        colors = [
            "#e91e63", "#9c27b0", "#673ab7", "#3f51b5", "#2196f3",
            "#00bcd4", "#009688", "#4caf50", "#ff9800", "#ff5722"
        ]
        idx = hash(agent_name) % len(colors)
        return colors[idx]

    def _escape_html(self, text: str) -> str:
        """转义 HTML 特殊字符"""
        if not isinstance(text, str):
            text = str(text)
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") \
                   .replace('"', "&quot;").replace("'", "&#039;")

    def save_to_file(self, chain: ChainOfThought, file_path: str) -> Path:
        """
        保存到文件

        Args:
            chain: 思维链数据
            file_path: 输出文件路径

        Returns:
            Path 对象
        """
        path = Path(file_path)
        self.generate_html(chain, str(path))
        return path

    def generate_json(self, chain: ChainOfThought) -> Dict[str, Any]:
        """生成 JSON 格式数据"""
        return chain.to_dict()
