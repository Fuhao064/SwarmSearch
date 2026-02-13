# SwarmSearch Implementation Summary

## 项目概述

SwarmSearch 是一个基于 LangGraph 的深度研究（DeepResearch）系统，实现了多步骤研究流程，包括查询分解、智能搜索、信息综合和递归研究。

## 已实现功能

### 1. 核心架构

#### 状态管理 (`src/models/state.py`)
- **ResearchState**: 主状态类，追踪研究全过程
- **SubQuery**: 子查询模型，支持递归深度
- **SearchResult**: 统一搜索结果格式
- **ResearchNote**: 研究发现和综合结果
- **ResearchConfig**: 可配置的研究参数

#### 工作流编排 (`src/graph/builder.py`)
- 使用 LangGraph 构建条件工作流
- 支持以下节点：
  - `decompose`: 查询分解
  - `search`: 搜索执行
  - `synthesize`: 信息综合
  - `evaluate`: 进度评估
  - `finalize`: 最终答案生成
- 智能路由：根据状态自动决定下一步

### 2. 节点实现

#### 查询分解器 (`src/nodes/decomposer.py`)
- 使用 LLM 将复杂查询分解为子查询
- 支持自定义子查询数量
- JSON 格式的结构化输出
- 错误回退机制

#### 搜索执行器 (`src/nodes/searcher.py`)
- 异步并发搜索
- 支持批量处理多个子查询
- 错误处理和重试机制

#### 综合器 (`src/nodes/synthesizer.py`)
- 整合多个搜索结果
- 生成结构化的研究笔记
- 置信度评估

#### 评估器 (`src/nodes/evaluator.py`)
- 使用 LLM 评估研究进度
- 支持三种决策：
  - `continue`: 继续研究
  - `finalize`: 完成研究
  - `deep_dive`: 深度探索特定主题
- 自动识别研究空白

#### 最终生成器 (`src/nodes/finalizer.py`)
- 生成综合的最终答案
- Markdown 格式输出
- 支持中途摘要生成

### 3. 搜索工具 (`src/tools/search.py`)

#### 支持的搜索 API
- **Tavily**: 高级搜索 API，支持原始内容提取
- **Serper**: Google 搜索 API

#### 搜索管理器
- 统一接口管理多个搜索工具
- 自动初始化可用工具
- 支持偏好设置和回退机制

### 4. 配置管理 (`config/settings.py`)

- 环境变量支持
- 分层配置结构
- 类型安全的配置类

### 5. 辅助工具 (`src/utils/helpers.py`)

- 重试装饰器
- 并发控制
- 计时器工具
- 文本处理函数

## 项目结构

```
SwarmSearch/
├── src/
│   ├── __init__.py
│   ├── graph/
│   │   ├── __init__.py
│   │   └── builder.py          # LangGraph 工作流
│   ├── nodes/
│   │   ├── __init__.py
│   │   ├── decomposer.py       # 查询分解
│   │   ├── searcher.py         # 搜索执行
│   │   ├── synthesizer.py      # 信息综合
│   │   ├── evaluator.py        # 进度评估
│   │   └── finalizer.py        # 最终答案
│   ├── tools/
│   │   ├── __init__.py
│   │   └── search.py           # 搜索 API 集成
│   ├── models/
│   │   ├── __init__.py
│   │   └── state.py            # 数据模型
│   └── utils/
│       ├── __init__.py
│       └── helpers.py          # 辅助函数
├── config/
│   └── settings.py             # 配置管理
├── tests/
│   ├── __init__.py
│   └── test_state.py           # 状态模型测试
├── main.py                     # 入口点和 CLI
├── example.py                  # 使用示例
├── requirements.txt            # 依赖
├── pyproject.toml              # 项目配置
├── setup.py                    # 安装脚本
├── .env.example                # 环境变量示例
├── README.md                   # 项目文档
└── IMPLEMENTATION_SUMMARY.md   # 本文件
```

## 使用方法

### 1. 安装依赖

```bash
# 创建 conda 环境
conda create -n ALLinALL python=3.11
conda activate ALLinALL

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，添加 API 密钥
```

### 3. 运行研究

```bash
# 命令行方式
python main.py "你的研究问题"

# 或者运行示例
python example.py
```

## 关键特性

1. **模块化设计**：每个节点独立实现，易于扩展和维护
2. **类型安全**：全面使用 Pydantic 进行数据验证
3. **异步支持**：所有 I/O 操作均为异步，提高性能
4. **错误处理**：完善的错误处理和回退机制
5. **可配置性**：通过环境变量和配置文件灵活配置
6. **递归研究**：支持自动深度探索子主题

## 后续扩展建议

1. **缓存系统**：添加搜索结果缓存，避免重复搜索
2. **向量数据库**：集成向量存储，支持语义搜索
3. **Web 界面**：开发 Gradio/Streamlit 界面
4. **更多搜索源**：集成更多搜索 API（Bing, DuckDuckGo 等）
5. **多语言支持**：支持非英语查询和结果
6. **代理集成**：与其他 LangChain 代理集成

## 许可证

MIT License
