# Vector Store 设计文档

**日期**: 2026-02-21
**主题**: 构建向量数据库存储研究案例
**作者**: Claude Code

## 概述

为 SwarmSearch 项目添加向量数据库功能，支持语义搜索历史研究案例。使用 ChromaDB 作为向量数据库，支持本地和 LLM 两种嵌入方式。

## 需求

- **使用场景**: 语义搜索历史研究
- **向量数据库**: ChromaDB
- **存储内容**: 完整研究报告
- **嵌入模型**: 两者都支持（本地 sentence-transformers + 项目现有 LLM 提供商）

## 架构设计

### 目录结构

```
src/
├── vector_store/              # 向量存储模块
│   ├── __init__.py
│   ├── base.py               # VectorStore 抽象基类
│   ├── chroma_store.py       # ChromaDB 实现
│   ├── embeddings.py         # 嵌入提供者
│   └── models.py             # 数据模型
└── swarm_research.py         # 集成向量存储
```

### 核心组件

| 组件 | 职责 |
|------|------|
| `VectorStore` | 抽象基类，定义 `add()`、`search()`、`delete()` 等接口 |
| `ChromaDBStore` | ChromaDB 具体实现 |
| `EmbeddingProvider` | 嵌入提供者抽象基类 |
| `LocalEmbeddingProvider` | 使用 sentence-transformers 本地生成嵌入 |
| `LLMEmbeddingProvider` | 使用项目现有 LLM 提供商生成嵌入 |
| `ResearchRecord` | 研究案例数据模型 |

## 数据模型

### ResearchRecord

```python
@dataclass
class ResearchRecord:
    # 主键
    record_id: str                # UUID

    # 研究内容
    query: str                    # 原始研究查询
    report_title: str             # 报告标题
    report_markdown: str          # 完整 Markdown 报告
    report_summary: str           # 摘要（用于嵌入）

    # 元数据
    created_at: datetime          # 创建时间
    completed_at: datetime        # 完成时间
    session_id: str               # 会话 ID
    iterations: int               # 迭代次数

    # 统计信息
    word_count: int               # 报告字数
    sections_count: int           # 章节数
    confidence_score: float       # 置信度

    # 标签（可选，用于过滤）
    tags: List[str]               # 自动生成或用户添加的标签
```

### 向量存储 Schema

- **Collection Name**: `swarmsearch_research`
- **Embedding Dimension**: 取决于嵌入模型（384 for all-MiniLM-L6-v2）
- **Indexed Field**: `report_summary` 或 `query + report_summary` 组合
- **Metadata Fields**: 所有 `ResearchRecord` 字段

## API 设计

### VectorStore 基类

```python
class VectorStore(ABC):
    @abstractmethod
    async def add(self, record: ResearchRecord) -> str:
        """添加研究记录，返回 record_id"""

    @abstractmethod
    async def search(
        self,
        query: str,
        top_k: int = 5,
        filter_metadata: Optional[Dict] = None
    ) -> List[SearchResult]:
        """语义搜索相似研究"""

    @abstractmethod
    async def get(self, record_id: str) -> Optional[ResearchRecord]:
        """根据 ID 获取记录"""

    @abstractmethod
    async def delete(self, record_id: str) -> bool:
        """删除记录"""

    @abstractmethod
    async def list(self, limit: int = 100) -> List[ResearchRecord]:
        """列出最近的记录"""
```

### SwarmResearch 扩展

```python
class SwarmResearch:
    async def research_with_vector_store(
        self,
        query: str,
        max_iterations: int = 15,
        verbose: bool = False,
        auto_save: bool = True,
        search_similar_first: bool = False
    ) -> Dict[str, Any]:
        """研究并自动保存到向量库"""

    async def search_similar_research(
        self,
        query: str,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """搜索相似的历史研究"""

    async def get_research_record(
        self,
        record_id: str
    ) -> Optional[Dict[str, Any]]:
        """获取特定的研究记录"""
```

### VectorStoreConfig

```python
@dataclass
class VectorStoreConfig:
    # ChromaDB 配置
    persist_directory: str = "./data/vector_store"
    collection_name: str = "swarmsearch_research"

    # 嵌入配置
    embedding_provider: str = "local"  # "local" 或 "llm"
    local_embedding_model: str = "all-MiniLM-L6-v2"

    # 搜索配置
    default_top_k: int = 5
    similarity_threshold: float = 0.7
```

## 数据流程

### 研究完成后自动保存流程

```
SwarmResearch.research() 完成
    ↓
生成 ResearchRecord（从结果中提取）
    ↓
生成嵌入向量（通过 EmbeddingProvider）
    ↓
存储到 ChromaDB
    ↓
返回 record_id
```

### 搜索流程

```
用户查询 → 生成查询嵌入
                ↓
        ChromaDB 相似度搜索
                ↓
        返回最相似的 top_k 条记录
                ↓
        附带相似度分数和元数据
```

## 依赖

```txt
# 向量数据库
chromadb>=0.5.0

# 本地嵌入模型
sentence-transformers>=2.5.0
```

## 错误处理

- ChromaDB 连接失败时记录警告但不阻塞研究流程
- 嵌入生成失败时有降级策略（可配置是否跳过）
- 提供健康检查方法 `VectorStore.health_check()`
