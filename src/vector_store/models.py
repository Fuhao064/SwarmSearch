"""Data models for vector store."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Any, Optional


@dataclass
class ResearchRecord:
    """Research record stored in vector database."""
    # 研究内容（必须提供，无默认值）
    query: str
    report_title: str
    report_markdown: str
    report_summary: str

    # 主键（有默认值，必须放在无默认值字段之后）
    record_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    # 元数据
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    session_id: str = ""
    iterations: int = 0

    # 统计信息
    word_count: int = 0
    sections_count: int = 0
    confidence_score: float = 0.0

    # 标签（可选，用于过滤）
    tags: List[str] = field(default_factory=list)

    def to_metadata(self) -> Dict[str, Any]:
        """Convert to metadata dictionary for ChromaDB."""
        return {
            "record_id": self.record_id,
            "query": self.query,
            "report_title": self.report_title,
            "report_markdown": self.report_markdown,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "session_id": self.session_id,
            "iterations": self.iterations,
            "word_count": self.word_count,
            "sections_count": self.sections_count,
            "confidence_score": self.confidence_score,
            "tags": ",".join(self.tags) if self.tags else "",
        }

    @classmethod
    def from_metadata(cls, metadata: Dict[str, Any], document: Optional[str] = None) -> "ResearchRecord":
        """Create from metadata dictionary."""
        return cls(
            record_id=metadata.get("record_id", str(uuid.uuid4())),
            query=metadata.get("query", ""),
            report_title=metadata.get("report_title", ""),
            report_markdown=metadata.get("report_markdown", document or ""),
            report_summary=document or metadata.get("query", ""),
            created_at=datetime.fromisoformat(metadata["created_at"]) if metadata.get("created_at") else datetime.now(),
            completed_at=datetime.fromisoformat(metadata["completed_at"]) if metadata.get("completed_at") else None,
            session_id=metadata.get("session_id", ""),
            iterations=metadata.get("iterations", 0),
            word_count=metadata.get("word_count", 0),
            sections_count=metadata.get("sections_count", 0),
            confidence_score=metadata.get("confidence_score", 0.0),
            tags=metadata.get("tags", "").split(",") if metadata.get("tags") else [],
        )

    @classmethod
    def from_research_result(cls, result: Dict[str, Any]) -> "ResearchRecord":
        """Create from SwarmResearch research() result."""
        report = result.get("report", {})
        statistics = report.get("statistics", {})

        # 生成摘要（前 2000 字符）
        markdown = report.get("markdown", "")
        summary = markdown[:2000] if len(markdown) > 2000 else markdown
        if not summary:
            summary = result.get("query", "")

        return cls(
            query=result.get("query", ""),
            report_title=report.get("title", "Untitled Research"),
            report_markdown=markdown,
            report_summary=summary,
            session_id=result.get("session_id", ""),
            iterations=result.get("iterations", 0),
            word_count=report.get("word_count", 0),
            sections_count=statistics.get("sections_count", 0),
            confidence_score=statistics.get("synthesis_confidence", 0.0),
            completed_at=datetime.now(),
        )


@dataclass
class VectorSearchResult:
    """Result from vector similarity search."""
    record: ResearchRecord
    similarity_score: float
    distance: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "record_id": self.record.record_id,
            "query": self.record.query,
            "report_title": self.record.report_title,
            "report_summary": self.record.report_summary[:500] + "..." if len(self.record.report_summary) > 500 else self.record.report_summary,
            "similarity_score": self.similarity_score,
            "created_at": self.record.created_at.isoformat(),
            "word_count": self.record.word_count,
            "record": self.record,
        }
