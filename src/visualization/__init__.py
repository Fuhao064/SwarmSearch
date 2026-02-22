"""
SwarmSearch 可视化模块

提供研究路径、思维链和置信度热力图的可视化功能。
"""

from .data_models import (
    VisualizationData,
    ResearchPathGraph,
    ChainOfThought,
    GraphNode,
    GraphEdge,
    ThoughtStep,
    SourceValidation,
    FindingConfidence,
    NodeType,
    EdgeType,
    ThoughtType
)
from .tracer import ExecutionTracer
from .research_path import ResearchPathVisualizer
from .chain_of_thought import ChainOfThoughtVisualizer
from .confidence_heatmap import ConfidenceHeatmapVisualizer
from .html_generator import HTMLDashboardGenerator

__all__ = [
    # 数据模型
    "VisualizationData",
    "ResearchPathGraph",
    "ChainOfThought",
    "GraphNode",
    "GraphEdge",
    "ThoughtStep",
    "SourceValidation",
    "FindingConfidence",
    "NodeType",
    "EdgeType",
    "ThoughtType",
    # 追踪器
    "ExecutionTracer",
    # 可视化器
    "ResearchPathVisualizer",
    "ChainOfThoughtVisualizer",
    "ConfidenceHeatmapVisualizer",
    "HTMLDashboardGenerator",
]

__version__ = "1.0.0"
