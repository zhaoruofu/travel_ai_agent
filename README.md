# 🌍 旅行助手 Travel AI Agent (V2.0)

<div align="center">

![Python](https://img.shields.io/badge/Python-3.10-blue?logo=python)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-orange)
![FastAPI](https://img.shields.io/badge/FastAPI-Async%20Backend-009688?logo=fastapi)
![Streamlit](https://img.shields.io/badge/Streamlit-Interactive%20UI-FF4B4B?logo=streamlit)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Persistence-336791?logo=postgresql)
![Redis](https://img.shields.io/badge/Redis-Cache%20%26%20Progress-DC382D?logo=redis)
![FAISS](https://img.shields.io/badge/FAISS-Vector%20RAG-green)
![Langfuse](https://img.shields.io/badge/Langfuse-LLMOps%20Tracing-black)
![License](https://img.shields.io/badge/License-MulanPSL--2.0-blue)

**集成了 LangGraph 并行多智能体、FAISS 私域 RAG、冷热双层存储与完整 LLMOps 可观测性的旅行规划系统**

[特性亮点](#-特性亮点) • [系统架构](#-系统架构图) • [快速开始](#-快速开始) • [监控与成本核算](#-监控评估与成本控制-llmops) • [核心设计复盘](#-核心架构设计复盘)

</div>

---

## 🌟 特性亮点

- 🤖 **LangGraph 并行多智能体流水线**：景点顾问与天气专家在首个超步并发启动，经列表屏障边 (`add_edge(["budget", "weather"], "planner")`) 同步汇入行程总编，总耗时大幅降低。
- 📚 **私域向量知识库 (RAG)**：基于 **FAISS** + 本地轻量中文嵌入模型 (`BAAI/bge-small-zh-v1.5`)，零 API 嵌入成本，优先检索本地私藏小众路线与地道美食避坑指南。
- 🌤️ **标准 Tool Calling 实时天气**：通过 `@tool` + `bind_tools` 接入和风天气 API，内置 **Redis TTL 缓存**（3 小时），命中缓存毫秒级返回并避免重复扣费。
- ⚡ **异步解耦与实时节点进度流**：FastAPI `BackgroundTasks` + `asyncio.to_thread` 防阻塞隔离，结合 LangGraph `stream_mode="updates"` 实时推送各节点完成进度 (`20% -> 40% -> 60% -> 80% -> 100%`)。
- 💾 **冷热双层存储架构**：
  - **Redis（热层）**：承载高频轮询进度与天气 API 缓存。
  - **PostgreSQL（冷层）**：永久归档历史任务参数、最终攻略 JSON、Token 消耗与实际花销，支持历史攻略一键回放。
- 💬 **自然语言结构化抽取**：`/chat` 接口采用 `with_structured_output(..., method="function_calling")`，精准解析自然语言并禁止模型盲目脑补缺失天数。
- 📊 **完整 LLMOps 监控与 FinOps 计费**：
  - **全链路追踪**：无缝集成 **Langfuse**，可视化观测并行瀑布图、Tool 入参出参与每次推理延迟。
  - **实时成本账单**：利用 LangGraph `Annotated[list, operator.add]` 并发累加器精确统计每轮 Token 与人民币花销，并在前端卡片与 PostgreSQL 中记录留痕。
  - **系统健康大盘**：提供独立落盘日志 `server.log` 与 `GET /metrics` 端点，实时监控任务成功率、僵尸卡死任务与依赖心跳。

---

## 🏗️ 系统架构图

~~~text
[ 前端交互层: Streamlit (ui.py) ]
      │  ① 表单 / 自然语言提交 (POST /plan, /chat)
      │  ② 实时进度轮询 (GET /status/{task_id}) + 历史记录回放 (GET /history)
      ▼  ③ 展示运维耗时/Token/费用卡片 & Markdown 攻略导出
[ 网关与监控层: FastAPI (server.py) ]
      ├──▶ 异步后台协程 (BackgroundTasks + asyncio.to_thread) + server.log 异常捕获
      ├──▶ 系统监控大盘 (GET /metrics：成功率 / 卡死任务检测 / 总费用统计)
      ├──▶【热层: Redis】：实时节点进度 (20%->100%) + 天气缓存 (TTL=3h)
      └──▶【冷层: PostgreSQL】：历史任务与账单永久归档 (travel_tasks)
      │
      ▼ (触发并行推理 + 挂载 Langfuse CallbackHandler)
[ 多智能体编排核心: LangGraph (agent.py) ] ──────────▶ [ Langfuse 云端/自部署看板 ]
      │                                                  (Trace 瀑布图 / 延迟 / Prompt)
      ├──▶ [START]
      │      ├─── 并行分支 A ──▶ 🏛️ 景点顾问 (advisor_node)
      │      │                     │ 语义检索 ──▶ [FAISS 本地向量库] (knowledge_base.py)
      │      │                     ▼
      │      │                  💰 预算拆解官 (budget_node)
      │      │                     │
      │      └─── 并行分支 B ──▶ 🌤️ 天气专家 (weather_node)
      │                            │ bind_tools ──▶ [和风天气 + Redis缓存] (step2_tools.py)
      │                            │
      └──▶ [屏障聚合] ─────────────┴──────────────┐
                                                  ▼
                                          📅 行程总编 (planner_node) ──▶ [汇总 + Token 账单] ──▶ [END]
~~~

---

## 📂 项目结构

~~~text
├── agent.py               # LangGraph 核心：并行状态机、节点隔离、Token 累加与 Langfuse 回调
├── server.py              # FastAPI 后端：异步任务、结构化对话、/metrics 监控与异常日志
├── ui.py                  # Streamlit 前端：表单/对话双入口、状态机、成本卡片与历史回放
├── step2_tools.py         # 外部工具：和风天气 API 封装与 Redis 缓存层
├── db.py                  # 存储层：SQLAlchemy PostgreSQL ORM 模型与 Redis 工具集
├── knowledge_base.py      # RAG 模块：文档切片、BGE 中文向量化与 FAISS 索引检索
├── knowledge/             # 本地私域攻略文档目录 (*.txt)
├── Dockerfile             # 容器化镜像构建文件
├── docker-compose.yml     # 四大服务 (Backend/Frontend/PostgreSQL/Redis) 一键编排
├── requirements.txt       # 项目核心依赖清单
├── .env.example           # 环境变量安全模板
├── .gitignore             # Git 安全忽略规则
└── LICENSE                # MulanPSL-2.0 开源许可证
~~~

---

## 🚀 快速开始

### 方式 A：Docker Compose 一键部署（推荐）

1. 克隆本仓库并进入目录：
~~~bash
git clone https://gitee.com/你的用户名/travel-ai-agent-v2.0.git
cd travel-ai-agent-v2.0
~~~

2. 配置环境变量：
~~~bash
cp .env.example .env
# 编辑 .env，填入你的 OPENAI_API_KEY（必填）、和风天气与 Langfuse Key（选填）
~~~

3. 一键构建并启动全部服务：
~~~bash
docker compose up -d --build
~~~

4. 访问应用：
- 🌐 前端交互界面：`http://localhost:8501`
- 📚 API 接口文档 (Swagger)：`http://localhost:8080/docs`
- 📈 系统运行监控大盘：`http://localhost:8080/metrics`

---

### 方式 B：本地源码运行

1. 创建并激活 Conda 环境：
~~~bash
conda create -n travel python=3.10 -y
conda activate travel
pip install -r requirements.txt
~~~

2. 启动本地 PostgreSQL 与 Redis，并初始化配置：
~~~bash
service postgresql start
service redis-server start
cp .env.example .env
~~~

3. 启动后端与前端：
~~~bash
# 终端 1：启动 FastAPI 后端
python server.py

# 终端 2：启动 Streamlit 前端
streamlit run ui.py --server.port=8501 --server.address=0.0.0.0
~~~

---

## 📊 监控、评估与成本控制 (LLMOps)

1. **FinOps 精确计费**：每次任务通过 `extract_tokens` 捕获底层 `usage_metadata` / `response_metadata`，经 LangGraph `operator.add` 安全汇总后存入 PostgreSQL，并在前端直观展示耗时、消耗 Tokens 与人民币花费。
2. **Langfuse 链路追踪**：在 `.env` 配置 `LANGFUSE_PUBLIC_KEY`、`LANGFUSE_SECRET_KEY` 后自动启用，可零入侵查看并行节点执行时间轴与 Tool 调用明细；未配置时自动降级跳过，不影响主流程。
3. **系统监控端点 (`GET /metrics`)**：实时汇总 PostgreSQL 与 Redis 连通性、任务成功率、超 3 分钟卡死任务预警及累计总成本。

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
EOFcat << 'EOF' > README.md
# 🌍 旅行助手 Travel AI Agent (V2.0)

<div align="center">

![Python](https://img.shields.io/badge/Python-3.10-blue?logo=python)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-orange)
![FastAPI](https://img.shields.io/badge/FastAPI-Async%20Backend-009688?logo=fastapi)
![Streamlit](https://img.shields.io/badge/Streamlit-Interactive%20UI-FF4B4B?logo=streamlit)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Persistence-336791?logo=postgresql)
![Redis](https://img.shields.io/badge/Redis-Cache%20%26%20Progress-DC382D?logo=redis)
![FAISS](https://img.shields.io/badge/FAISS-Vector%20RAG-green)
![Langfuse](https://img.shields.io/badge/Langfuse-LLMOps%20Tracing-black)
![License](https://img.shields.io/badge/License-MulanPSL--2.0-blue)

**集成了 LangGraph 并行多智能体、FAISS 私域 RAG、冷热双层存储与完整 LLMOps 可观测性的旅行规划系统**

[特性亮点](#-特性亮点) • [系统架构](#-系统架构图) • [快速开始](#-快速开始) • [监控与成本核算](#-监控评估与成本控制-llmops) • [核心设计复盘](#-核心架构设计复盘)

</div>

---

## 🌟 特性亮点

- 🤖 **LangGraph 并行多智能体流水线**：景点顾问与天气专家在首个超步并发启动，经列表屏障边 (`add_edge(["budget", "weather"], "planner")`) 同步汇入行程总编，总耗时大幅降低。
- 📚 **私域向量知识库 (RAG)**：基于 **FAISS** + 本地轻量中文嵌入模型 (`BAAI/bge-small-zh-v1.5`)，零 API 嵌入成本，优先检索本地私藏小众路线与地道美食避坑指南。
- 🌤️ **标准 Tool Calling 实时天气**：通过 `@tool` + `bind_tools` 接入和风天气 API，内置 **Redis TTL 缓存**（3 小时），命中缓存毫秒级返回并避免重复扣费。
- ⚡ **异步解耦与实时节点进度流**：FastAPI `BackgroundTasks` + `asyncio.to_thread` 防阻塞隔离，结合 LangGraph `stream_mode="updates"` 实时推送各节点完成进度 (`20% -> 40% -> 60% -> 80% -> 100%`)。
- 💾 **冷热双层存储架构**：
  - **Redis（热层）**：承载高频轮询进度与天气 API 缓存。
  - **PostgreSQL（冷层）**：永久归档历史任务参数、最终攻略 JSON、Token 消耗与实际花销，支持历史攻略一键回放。
- 💬 **自然语言结构化抽取**：`/chat` 接口采用 `with_structured_output(..., method="function_calling")`，精准解析自然语言并禁止模型盲目脑补缺失天数。
- 📊 **完整 LLMOps 监控与 FinOps 计费**：
  - **全链路追踪**：无缝集成 **Langfuse**，可视化观测并行瀑布图、Tool 入参出参与每次推理延迟。
  - **实时成本账单**：利用 LangGraph `Annotated[list, operator.add]` 并发累加器精确统计每轮 Token 与人民币花销，并在前端卡片与 PostgreSQL 中记录留痕。
  - **系统健康大盘**：提供独立落盘日志 `server.log` 与 `GET /metrics` 端点，实时监控任务成功率、僵尸卡死任务与依赖心跳。

---

## 🏗️ 系统架构图

~~~text
[ 前端交互层: Streamlit (ui.py) ]
      │  ① 表单 / 自然语言提交 (POST /plan, /chat)
      │  ② 实时进度轮询 (GET /status/{task_id}) + 历史记录回放 (GET /history)
      ▼  ③ 展示运维耗时/Token/费用卡片 & Markdown 攻略导出
[ 网关与监控层: FastAPI (server.py) ]
      ├──▶ 异步后台协程 (BackgroundTasks + asyncio.to_thread) + server.log 异常捕获
      ├──▶ 系统监控大盘 (GET /metrics：成功率 / 卡死任务检测 / 总费用统计)
      ├──▶【热层: Redis】：实时节点进度 (20%->100%) + 天气缓存 (TTL=3h)
      └──▶【冷层: PostgreSQL】：历史任务与账单永久归档 (travel_tasks)
      │
      ▼ (触发并行推理 + 挂载 Langfuse CallbackHandler)
[ 多智能体编排核心: LangGraph (agent.py) ] ──────────▶ [ Langfuse 云端/自部署看板 ]
      │                                                  (Trace 瀑布图 / 延迟 / Prompt)
      ├──▶ [START]
      │      ├─── 并行分支 A ──▶ 🏛️ 景点顾问 (advisor_node)
      │      │                     │ 语义检索 ──▶ [FAISS 本地向量库] (knowledge_base.py)
      │      │                     ▼
      │      │                  💰 预算拆解官 (budget_node)
      │      │                     │
      │      └─── 并行分支 B ──▶ 🌤️ 天气专家 (weather_node)
      │                            │ bind_tools ──▶ [和风天气 + Redis缓存] (step2_tools.py)
      │                            │
      └──▶ [屏障聚合] ─────────────┴──────────────┐
                                                  ▼
                                          📅 行程总编 (planner_node) ──▶ [汇总 + Token 账单] ──▶ [END]
~~~

---

## 📂 项目结构

~~~text
├── agent.py               # LangGraph 核心：并行状态机、节点隔离、Token 累加与 Langfuse 回调
├── server.py              # FastAPI 后端：异步任务、结构化对话、/metrics 监控与异常日志
├── ui.py                  # Streamlit 前端：表单/对话双入口、状态机、成本卡片与历史回放
├── step2_tools.py         # 外部工具：和风天气 API 封装与 Redis 缓存层
├── db.py                  # 存储层：SQLAlchemy PostgreSQL ORM 模型与 Redis 工具集
├── knowledge_base.py      # RAG 模块：文档切片、BGE 中文向量化与 FAISS 索引检索
├── knowledge/             # 本地私域攻略文档目录 (*.txt)
├── Dockerfile             # 容器化镜像构建文件
├── docker-compose.yml     # 四大服务 (Backend/Frontend/PostgreSQL/Redis) 一键编排
├── requirements.txt       # 项目核心依赖清单
├── .env.example           # 环境变量安全模板
├── .gitignore             # Git 安全忽略规则
└── LICENSE                # MulanPSL-2.0 开源许可证
~~~

---

## 🚀 快速开始

### 方式 A：Docker Compose 一键部署（推荐）

1. 克隆本仓库并进入目录：
~~~bash
git clone https://gitee.com/你的用户名/travel-ai-agent-v2.0.git
cd travel-ai-agent-v2.0
~~~

2. 配置环境变量：
~~~bash
cp .env.example .env
# 编辑 .env，填入你的 OPENAI_API_KEY（必填）、和风天气与 Langfuse Key（选填）
~~~

3. 一键构建并启动全部服务：
~~~bash
docker compose up -d --build
~~~

4. 访问应用：
- 🌐 前端交互界面：`http://localhost:8501`
- 📚 API 接口文档 (Swagger)：`http://localhost:8080/docs`
- 📈 系统运行监控大盘：`http://localhost:8080/metrics`

---

### 方式 B：本地源码运行

1. 创建并激活 Conda 环境：
~~~bash
conda create -n travel python=3.10 -y
conda activate travel
pip install -r requirements.txt
~~~

2. 启动本地 PostgreSQL 与 Redis，并初始化配置：
~~~bash
service postgresql start
service redis-server start
cp .env.example .env
~~~

3. 启动后端与前端：
~~~bash
# 终端 1：启动 FastAPI 后端
python server.py

# 终端 2：启动 Streamlit 前端
streamlit run ui.py --server.port=8501 --server.address=0.0.0.0
~~~

---

## 📊 监控、评估与成本控制 (LLMOps)

1. **FinOps 精确计费**：每次任务通过 `extract_tokens` 捕获底层 `usage_metadata` / `response_metadata`，经 LangGraph `operator.add` 安全汇总后存入 PostgreSQL，并在前端直观展示耗时、消耗 Tokens 与人民币花费。
2. **Langfuse 链路追踪**：在 `.env` 配置 `LANGFUSE_PUBLIC_KEY`、`LANGFUSE_SECRET_KEY` 后自动启用，可零入侵查看并行节点执行时间轴与 Tool 调用明细；未配置时自动降级跳过，不影响主流程。
3. **系统监控端点 (`GET /metrics`)**：实时汇总 PostgreSQL 与 Redis 连通性、任务成功率、超 3 分钟卡死任务预警及累计总成本。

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
