# SwarmSearch

基于 LangGraph 的深度研究（DeepResearch）系统

## 项目概述

SwarmSearch 是一个智能研究助手，能够：

- **分解复杂查询**：将复杂问题分解为可管理的子查询
- **智能信息收集**：使用多个搜索 API 收集相关信息
- **信息综合**：整合多个来源的信息，生成全面的研究笔记
- **递归研究**：自动识别知识空白并深入探索
- **生成最终答案**：提供结构化、有引用的综合答案

## 技术栈

- **LangGraph**：工作流编排和状态管理
- **LangChain**：LLM 交互和提示管理
- **OpenAI GPT**：用于查询分解、综合和评估
- **Tavily/Serper**：搜索 API 集成
- **Pydantic**：数据验证和序列化
- **aiohttp**：异步 HTTP 客户端

## 安装

### 1. 克隆仓库

```bash
cd SwarmSearch
```

### 2. 创建 conda 环境

```bash
conda create -n ALLinALL python=3.11
conda activate ALLinALL
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，添加你的 API 密钥
```

## 使用方法

### 命令行界面

```bash
# 基本用法
python main.py "What are the latest developments in quantum computing?"

# 指定最大迭代次数
python main.py "Your research query" -i 3

# 保存结果到文件
python main.py "Your research query" -o results.md

# 静默模式（仅输出最终结果）
python main.py "Your research query" --verbose false
```

### 编程接口

```python
import asyncio
from main import SwarmSearch
from src.models.state import ResearchConfig

async def main():
    # 使用默认配置
    swarm = SwarmSearch()

    # 或者使用自定义配置
    config = ResearchConfig(
        max_iterations=3,
        max_subqueries=5,
        min_confidence_score=0.8,
        llm_model="gpt-4o"
    )
    swarm = SwarmSearch(config=config)

    # 执行研究
    result = await swarm.research(
        query="What are the environmental impacts of electric vehicles?",
        verbose=True
    )

    # 访问结果
    print(f"Final Answer: {result.final_answer}")
    print(f"Confidence: {result.confidence_score}")
    print(f"Iterations: {result.iteration}")

    # 清理
    await swarm.close()

if __name__ == "__main__":
    asyncio.run(main())
```

## 项目结构

```
SwarmSearch/
├── src/
│   ├── __init__.py
│   ├── graph/
│   │   ├── __init__.py
│   │   └── builder.py          # LangGraph 工作流构建
│   ├── nodes/
│   │   ├── __init__.py
│   │   ├── decomposer.py       # 查询分解
│   │   ├── searcher.py         # 搜索执行
│   │   ├── synthesizer.py      # 信息综合
│   │   ├── evaluator.py        # 进度评估
│   │   └── finalizer.py        # 最终答案生成
│   ├── tools/
│   │   ├── __init__.py
│   │   └── search.py           # 搜索 API 集成
│   ├── models/
│   │   ├── __init__.py
│   │   └── state.py            # Pydantic 数据模型
│   └── utils/
│       ├── __init__.py
│       └── helpers.py          # 辅助函数
├── config/
│   └── settings.py             # 配置管理
├── tests/                      # 测试文件
├── main.py                     # 入口点
├── requirements.txt            # 依赖
├── .env.example                # 环境变量示例
└── README.md                   # 项目文档
```

## 工作流程

```
┌─────────────────┐
│   User Query    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Decompose      │──┐
│  (LLM)          │  │
└────────┬────────┘  │
         │          │
         ▼          │
┌─────────────────┐ │
│  Search         │ │
│  (Tavily/Serper)│ │
└────────┬────────┘ │
         │          │
         ▼          │
┌─────────────────┐ │
│  Synthesize     │ │
│  (LLM)          │ │
└────────┬────────┘ │
         │          │
         ▼          │
┌─────────────────┐ │
│  Evaluate       │─┘
│  (LLM)          │──┐
└────────┬────────┘  │
         │           │
    ┌────┴────┐      │
    ▼         ▼      │
┌───────┐  ┌────────┐│
│Continue│  │Finalize││
└───┬───┘  └────┬───┘│
    │           │    │
    └───────────┘    │
                     │
         ▼           │
    ┌──────────┐     │
    │ Deep Dive│─────┘
    └────┬─────┘
         │
         ▼
┌─────────────────┐
│  Final Answer   │
│  (Markdown)     │
└─────────────────┘
```

## 配置选项

### 研究配置 (ResearchConfig)

| 参数 | 类型 | 默认值 | 描述 |
|------|------|--------|------|
| max_iterations | int | 5 | 最大研究迭代次数 |
| max_subqueries | int | 3 | 每次分解的最大子查询数 |
| min_confidence_score | float | 0.7 | 最小置信度阈值 |
| enable_recursion | bool | True | 启用递归深度研究 |
| max_depth | int | 2 | 最大递归深度 |
| llm_model | str | gpt-4o-mini | LLM 模型名称 |
| temperature | float | 0.7 | LLM 温度参数 |

## API 密钥获取

### Tavily
1. 访问 [Tavily](https://tavily.com/)
2. 注册账户
3. 获取 API 密钥

### Serper
1. 访问 [Serper](https://serper.dev/)
2. 注册账户
3. 获取 API 密钥

### OpenAI
1. 访问 [OpenAI](https://platform.openai.com/)
2. 注册/登录账户
3. 创建 API 密钥

## 贡献

欢迎提交 Issue 和 Pull Request！

## 许可证

MIT License
