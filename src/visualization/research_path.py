"""
研究路径可视化器 - 使用 pyvis 生成交互式路径图
"""
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

try:
    from pyvis.network import Network
    PYVIS_AVAILABLE = True
except ImportError:
    PYVIS_AVAILABLE = False
    Network = None

from .data_models import ResearchPathGraph, NodeType, EdgeType

logger = logging.getLogger(__name__)


class ResearchPathVisualizer:
    """
    研究路径可视化器 - 生成交互式的研究路径图

    用法：
        visualizer = ResearchPathVisualizer()
        html_content = visualizer.generate_html(research_path_graph)
        visualizer.save_to_file(research_path_graph, "research_path.html")
    """

    # 节点颜色映射
    NODE_COLORS = {
        NodeType.AGENT: "#4287f5",
        NodeType.QUERY: "#32a852",
        NodeType.SUBQUERY: "#57c984",
        NodeType.SEARCH: "#f5a142",
        NodeType.SOURCE: "#f54242",
        NodeType.FINDING: "#9b42f5",
        NodeType.SYNTHESIS: "#f542d7",
        NodeType.REPORT: "#42f5e9"
    }

    # 节点形状映射
    NODE_SHAPES = {
        NodeType.AGENT: "box",
        NodeType.QUERY: "ellipse",
        NodeType.SUBQUERY: "ellipse",
        NodeType.SEARCH: "diamond",
        NodeType.SOURCE: "database",
        NodeType.FINDING: "star",
        NodeType.SYNTHESIS: "triangle",
        NodeType.REPORT: "square"
    }

    # 边颜色映射
    EDGE_COLORS = {
        EdgeType.HANDOFF: "#666666",
        EdgeType.DECOMPOSES: "#4287f5",
        EdgeType.SEARCHES: "#f5a142",
        EdgeType.REFERENCES: "#f54242",
        EdgeType.SYNTHESIZES: "#9b42f5",
        EdgeType.GENERATES: "#32a852"
    }

    def __init__(self, width: str = "100%", height: str = "800px"):
        if not PYVIS_AVAILABLE:
            logger.warning("pyvis is not available. Install with: pip install pyvis>=0.3.2")

        self.width = width
        self.height = height
        self.template = None

    def generate_html(self, graph: ResearchPathGraph, output_file: Optional[str] = None) -> str:
        """
        生成交互式 HTML

        Args:
            graph: 研究路径图
            output_file: 可选的输出文件路径

        Returns:
            HTML 字符串
        """
        if not PYVIS_AVAILABLE:
            return self._generate_fallback_html(graph)

        net = Network(
            height=self.height,
            width=self.width,
            directed=True,
            bgcolor="#ffffff",
            font_color="#333333"
        )

        # 设置物理引擎
        net.set_options("""
        {
            "physics": {
                "forceAtlas2Based": {
                    "springLength": 200
                },
                "minVelocity": 0.75,
                "solver": "forceAtlas2Based"
            },
            "interaction": {
                "hover": true,
                "navigationButtons": true
            }
        }
        """)

        # 添加节点
        for node in graph.nodes:
            color = self.NODE_COLORS.get(node.node_type, "#888888")
            shape = self.NODE_SHAPES.get(node.node_type, "ellipse")

            # 构建标题（悬停显示）
            title_parts = [f"<b>{node.label}</b>"]
            if node.description:
                title_parts.append(f"<br>{node.description}")
            if node.confidence is not None:
                title_parts.append(f"<br>置信度: {node.confidence:.2f}")
            title_parts.append(f"<br>时间: {node.timestamp.strftime('%H:%M:%S')}")

            # 置信度影响大小
            size = 30
            if node.confidence is not None:
                size = 20 + node.confidence * 30
            elif node.node_type == NodeType.AGENT:
                size = 40
            elif node.node_type == NodeType.QUERY:
                size = 45

            net.add_node(
                node.id,
                label=node.label[:25] + "..." if len(node.label) > 25 else node.label,
                title="".join(title_parts),
                color=color,
                shape=shape,
                size=size,
                group=node.node_type.name.lower()
            )

        # 添加边
        for edge in graph.edges:
            color = self.EDGE_COLORS.get(edge.edge_type, "#666666")

            net.add_edge(
                edge.source,
                edge.target,
                label=edge.label,
                color=color,
                arrows="to",
                smooth=True
            )

        # 生成 HTML
        if output_file:
            net.write_html(output_file, open_browser=False)
            with open(output_file, "r", encoding="utf-8") as f:
                return f.read()
        else:
            # 生成到临时字符串
            html_content = net.generate_html()
            return html_content

    def _generate_fallback_html(self, graph: ResearchPathGraph) -> str:
        """当 pyvis 不可用时生成静态 HTML"""
        nodes_json = json.dumps([n.to_dict() for n in graph.nodes])
        edges_json = json.dumps([e.to_dict() for e in graph.edges])

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>SwarmSearch 研究路径图</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 20px; }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        h1 {{ color: #333; }}
        .info {{ background: #f5f5f5; padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
        .nodes {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 20px; }}
        .node {{ padding: 10px 15px; border-radius: 5px; background: #e3f2fd; border: 1px solid #2196f3; }}
        .node.agent {{ background: #e3f2fd; border-color: #2196f3; }}
        .node.query {{ background: #e8f5e9; border-color: #4caf50; }}
        .node.source {{ background: #ffebee; border-color: #f44336; }}
        .node.finding {{ background: #f3e5f5; border-color: #9c27b0; }}
        pre {{ background: #f5f5f5; padding: 15px; border-radius: 8px; overflow-x: auto; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>研究路径图</h1>
        <div class="info">
            <p><strong>查询:</strong> {graph.query or 'N/A'}</p>
            <p><strong>开始时间:</strong> {graph.start_time.strftime('%Y-%m-%d %H:%M:%S') if graph.start_time else 'N/A'}</p>
            <p><strong>结束时间:</strong> {graph.end_time.strftime('%Y-%m-%d %H:%M:%S') if graph.end_time else 'N/A'}</p>
            <p><strong>节点数:</strong> {len(graph.nodes)}</p>
            <p><strong>边数:</strong> {len(graph.edges)}</p>
        </div>
        <h2>数据 (JSON)</h2>
        <h3>节点</h3>
        <pre>{json.dumps([n.to_dict() for n in graph.nodes], indent=2, ensure_ascii=False)}</pre>
        <h3>边</h3>
        <pre>{json.dumps([e.to_dict() for e in graph.edges], indent=2, ensure_ascii=False)}</pre>
    </div>
</body>
</html>
        """
        return html

    def save_to_file(self, graph: ResearchPathGraph, file_path: str) -> Path:
        """
        保存到文件

        Args:
            graph: 研究路径图
            file_path: 输出文件路径

        Returns:
            Path 对象
        """
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        html = self.generate_html(graph)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)

        return path

    def generate_json(self, graph: ResearchPathGraph) -> Dict[str, Any]:
        """生成 JSON 格式数据"""
        return graph.to_dict()
