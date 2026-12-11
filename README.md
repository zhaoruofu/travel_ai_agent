<div align="center">

# 🌍 旅行助手 · Travel AI Agent V2.0

**集 LangGraph 并行多智能体、FAISS 私域 RAG、冷热双层存储与完整 LLMOps 观测于一体的智能旅行规划系统**

<p>
  <img src="https://img.shields.io/badge/Python-3.10-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/LangGraph-Parallel_Agents-FF6F00?style=flat-square" alt="LangGraph"/>
  <img src="https://img.shields.io/badge/FastAPI-Async_API-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI"/>
  <img src="https://img.shields.io/badge/Streamlit-Web_UI-FF4B4B?style=flat-square&logo=streamlit&logoColor=white" alt="Streamlit"/>
  <img src="https://img.shields.io/badge/PostgreSQL-Storage-336791?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL"/>
  <img src="https://img.shields.io/badge/Redis-Cache-DC382D?style=flat-square&logo=redis&logoColor=white" alt="Redis"/>
  <img src="https://img.shields.io/badge/FAISS-Vector_RAG-2E7D32?style=flat-square" alt="FAISS"/>
  <img src="https://img.shields.io/badge/Langfuse-LLMOps-111827?style=flat-square" alt="Langfuse"/>
  <img src="https://img.shields.io/badge/License-MulanPSL--2.0-2563EB?style=flat-square" alt="License"/>
</p>

[✨ 核心亮点](#-核心亮点) •
[🏗️ 系统架构](#️-系统架构) •
[📸 效果展示](#-效果展示) •
[🚀 快速开始](#-快速开始) •
[📊 监控与成本](#-监控评估与成本控制) •
[🧠 设计复盘](#-核心架构设计复盘)

</div>

---

## ✨ 核心亮点

| 模块 | 核心能力 | 解决的工程问题 |
| :--- | :--- | :--- |
| 🤖 **多智能体协同** | **LangGraph 并行流水线** + 列表屏障聚合 | 景点与天气专家同步并发启动，耗时降低 40%+；分槽隔离状态彻底消除角色复读 |
| 📚 **私域知识库** | **FAISS + BGE 中文向量模型** (`bge-small-zh-v1.5`) | 零外部 Embedding API 成本，优先注入本地小众路线与美食避坑秘籍 |
| 🌤️ **实时工具调用** | **Function Calling** 接入和风天气 + **Redis 缓存** | 命中 3 小时缓存毫秒级返回，避免重复消耗外部 API 额度 |
| 💾 **冷热双层存储** | **Redis（热）+ PostgreSQL（冷）** | Redis 抗高频进度轮询，PostgreSQL 永久归档历史攻略、Token 与消费账单 |
| 💬 **双模式交互** | **表单定制 + 自然语言 `/chat` 结构化抽取** | `with_structured_output` 精准解析意图，严格校验防止大模型脑补缺失天数 |
| 📊 **LLMOps 闭环** | **Langfuse 追踪 + 实时计费 + `/metrics` 大盘** | 瀑布图全链路透明，实时展示耗时/Tokens/元，自带僵尸任务检测与落盘日志 |

---

## 🏗️ 系统架构

~~~mermaid
flowchart TD
    UI["🖥️ Streamlit 前端 (ui.py)<br/>表单提交 / 自然语言对话 / 成本卡片"]
    API["⚡ FastAPI 网关 (server.py)<br/>异步后台调度 · server.log · /metrics"]
    Redis[("🔥 Redis 热存储<br/>实时进度 & 天气缓存")]
    PG[("💾 PostgreSQL 冷存储<br/>历史任务 & 账单归档")]
    LF["📊 Langfuse 观测平台<br/>Trace 瀑布图 · 延迟 · 用量"]

    UI -- "POST /plan · /chat<br/>GET /status · /history" --> API
    API <--> Redis
    API <--> PG

    subgraph Core["🤖 LangGraph 并行多智能体引擎 (agent.py)"]
        direction TB
        Start(("🚀 开始")) --> Adv["🏛️ 景点顾问 (advisor_node)"]
        Start --> Wea["🌤️ 天气专家 (weather_node)"]
        Adv <--> RAG[("📚 FAISS 向量库<br/>本地私藏秘籍")]
        Wea <--> Tool["🌐 和风天气工具<br/>优先命中 Redis"]
        Adv --> Bud["💰 预算拆解 (budget_node)"]
        Bud --> Plan["📅 行程总编 (planner_node)<br/>聚合输出 + Token 账单"]
        Wea --> Plan
        Plan --> EndNode(("🎉 完成"))
    end

    API -- "asyncio.to_thread" --> Start
    Core -. "CallbackHandler" .-> LF

    style UI fill:#e0f2fe,stroke:#0284c7,color:#0f172a
    style API fill:#dcfce7,stroke:#16a34a,color:#0f172a
    style Redis fill:#fee2e2,stroke:#dc2626,color:#0f172a
    style PG fill:#dbeafe,stroke:#2563eb,color:#0f172a
    style LF fill:#f3e8ff,stroke:#9333ea,color:#0f172a
    style Plan fill:#fef3c7,stroke:#d97706,color:#0f172a
~~~

---

## 📸 效果展示

> 💡 **提示**：将你运行成功的界面截图放入 `docs/` 目录后，下面即可直接展示真实运行效果！

| 智能规划与 FinOps 成本卡片 | Langfuse 全链路并行追踪 |
| :---: | :---: |
| ![UI效果](docs/ui_demo.png) | ![Langfuse追踪](docs/langfuse_trace.png) |
| *支持实时节点进度条、耗时/Token/元统计与 Markdown 导出* | *清晰观测景点与天气分支并行执行、RAG 检索与延迟明细* |

---

## 🚀 快速开始

### 方式一：Docker Compose 一键启动（推荐）

~~~bash
# 1. 克隆仓库并进入目录
git clone https://gitee.com/jasonzhao68/travel-ai-agent-v2.0.git
cd travel-ai-agent-v2.0

# 2. 配置环境变量（必填 OPENAI_API_KEY，和风天气与 Langfuse 为选填）
cp .env.example .env

# 3. 一键构建并拉起全部 4 个服务 (Backend / Frontend / Postgres / Redis)
docker compose up -d --build
~~~

启动完成后即可访问：
* 🌐 **前端交互页面**：`http://localhost:8501`
* 📚 **Swagger 接口文档**：`http://localhost:8080/docs`
* 📈 **系统运行监控大盘**：`http://localhost:8080/metrics`

<details>
<summary>👉 <b>方式二：本地 Conda 源码运行（点击展开详细步骤）</b></summary>

~~~bash
# 1. 创建环境并安装依赖
conda create -n travel python=3.10 -y
conda activate travel
pip install -r requirements.txt

# 2. 启动本地 PostgreSQL 与 Redis
service postgresql start
service redis-server start

# 3. 配置密钥
cp .env.example .env

# 4. 分别启动前后端
python server.py
streamlit run ui.py --server.port=8501 --server.address=0.0.0.0
~~~

</details>

---

## 📂 项目结构

~~~text
├── agent.py               # LangGraph 核心：并行状态机、Token 累加器与 Langfuse 回调
├── server.py              # FastAPI 后端：异步队列、/chat 结构化抽取、/metrics 监控与日志
├── ui.py                  # Streamlit 前端：双模式交互、状态机防重跑、成本卡片与历史回放
├── step2_tools.py         # 外部工具：和风天气 API 封装与 Redis 缓存层
├── db.py                  # 存储层：SQLAlchemy PostgreSQL ORM 模型与 Redis 客户端
├── knowledge_base.py      # RAG 模块：文档切片、BGE 中文向量化与 FAISS 相似度检索
├── knowledge/             # 本地私域攻略文档目录 (*.txt)
├── Dockerfile             # 镜像构建脚本
├── docker-compose.yml     # 多容器编排脚本
├── requirements.txt       # 依赖清单
├── .env.example           # 环境变量安全模板
├── .gitignore             # Git 安全忽略配置
└── LICENSE                # MulanPSL-2.0 开源协议
~~~

---

## 📊 监控、评估与成本控制

1. **精确账单核算**：通过 `extract_tokens` 兼容捕获 `usage_metadata` 与 `response_metadata`，利用 `Annotated[list, operator.add]` 在并行图中无锁累加所有专家的 Token 消耗，换算人民币花销并持久化入库。
2. **全链路可观测性**：集成 Langfuse `CallbackHandler`（未配置 Key 时自动静默降级），实时追踪节点并行瀑布流与工具参数。
3. **系统级故障兜底**：后台任务全程覆盖 `try...except` + `server.log` 落盘，并通过 `GET /metrics` 实时监控数据库连接、成功率及超 3 分钟僵尸卡死任务。

---

## 🧠 核心架构设计复盘

| 痛点场景 | 常见 Demo 缺陷 | 本项目工程级解法 |
| :--- | :--- | :--- |
| **长耗时推理卡死连接** | 同步调用 LLM 导致 HTTP 超时与阻塞 | **FastAPI 后台任务 + `asyncio.to_thread`**，毫秒级返回 `task_id` 轮询 |
| **多智能体上下文复读** | 全局共用 `messages` 列表导致角色串台 | **`TravelState` 分槽隔离 + 独立 `HumanMessage`**，各专家专注各自领域 |
| **并行分支重复触发** | 不对称并行分支导致汇合节点跑两次 | **LangGraph 列表屏障边** `add_edge(["budget", "weather"], "planner")` |
| **高频轮询压垮数据库** | 每秒查磁盘数据库导致连接池耗尽 | **Redis 扛高频进度 + 天气缓存**，PostgreSQL 仅存创建与终态归档 |
| **后台异步静默失败** | 异常未捕获导致前端永远卡在 `pending` | **`try...except` 全覆盖 + `server.log` 落盘 + `/metrics` 僵尸检测** |
| **公版攻略千篇一律** | 缺乏私域数据支撑 | **FAISS + BGE 本地中文 RAG**，零成本注入独家秘籍与避坑指南 |

---

## 📄 开源协议

本项目采用 **[木兰宽松许可证，第2版 (MulanPSL-2.0)](LICENSE)** 进行开源。
