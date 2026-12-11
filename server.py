import asyncio
import uuid
from agent import run_travel_plan, llm
from langchain_core.messages import SystemMessage, HumanMessage
from typing import Dict, Any, Optional
from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field
import uvicorn
from db import init_db, sessionLocal, TravelTask, set_task_progress, get_task_progress

# 直接导入第3关写好的多智能体大脑
from agent import run_travel_plan

app = FastAPI(title="Mini 旅小智 API", version="2.0.0")

# 启动时在 PostgreSQL 中自动创建 travel_tasks 表
init_db()


import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("server.log", encoding="utf-8"),  # 永久存盘
        logging.StreamHandler(),                              # 同时打印到终端
    ],
)
logger = logging.getLogger("travel_server")





# 1, 定义接口的请求/响应数据模型（自带校验 + swagger示例）
class PlanRequest(BaseModel):
    destination: str = Field(..., examples=["北京"])
    days: int = Field(..., ge=1, le=30, examples=[3]) # 限制1-30天
    budget: str = Field(..., examples=["中等预算"])
    user_prompt: str = Field(default="无特殊要求", examples=["带父母出行少走路，不吃酸，风格轻松幽默"])

class PlanResponse(BaseModel):
    task_id: str
    status: str
    message: str

class TaskStatus(BaseModel):
    task_id: str
    status: str     # pending -> running -> completed / failed
    progress: int   # 0 ~ 100
    message: str
    result: Optional[Dict[str, Any]] = None

# 抽一个公共的“创建任务”函数，/plan 和 /chat 都能用
def __create_db_task(req: PlanRequest) -> str:
    task_id = str(uuid.uuid4())
    with sessionLocal() as db:
        db_task = TravelTask(
            id=task_id,
            destination=req.destination,
            days=req.days,
            budget=req.budget,
            user_prompt=req.user_prompt,
            status="pending",
        )
        db.add(db_task)
        db.commit()
    set_task_progress(task_id, "pending", 10, "任务已入库，准备启动....")
    return task_id

class ChatInput(BaseModel):
    message: str = Field(..., examples=["我想下周带爸妈去杭州玩4天,预算6000,不吃酸少爬山"])

class ChatExtract(BaseModel):
    destination: Optional[str] = Field(default=None, description="目的地城市名,未提及则为None")
    days: Optional[int] = Field(default=None, description="游玩天数,未提及则为None")
    budget: str = Field(default="中等预算", description="预算描述,未提及则为中等预算")
    user_prompt: str = Field(default="无特殊要求", description="提取出的同行人员、饮食禁忌、节奏或风格等自由要求")
    can_proceed: bool = Field(default="只有当 destination 和 days 都明确提取到时才为 True, 否则为False", description="预算描述,未提及则为中等预算")
    reply: str = Field(description="向用户展示的回复或追问,(若信息不全，礼貌追问缺失的目的地或天数)")

# 注意：DeepSeek 兼容接口建议显式指定 method="function_calling"
structured_llm = llm.with_structured_output(ChatExtract, method="function_calling")


@app.post("/chat")
async def chat_plan(req: ChatInput, background_tasks: BackgroundTasks):
    msgs = [
        SystemMessage(content="你是旅小智。从用户自然语言中提取旅行规划要素。只要缺少目的地或天数，can_proceed 必须为 False 并礼貌追问。"),
        HumanMessage(content=req.message),
    ]
    # 同样放进 to_thread 避免阻塞事件循环！
    extracted: ChatExtract = await asyncio.to_thread(structured_llm.invoke, msgs)

    if extracted.can_proceed and extracted.destination and extracted.days:
        plan_req = PlanRequest(
            destination=extracted.destination,
            days=extracted.days,
            budget=extracted.budget,
            user_prompt=extracted.user_prompt,
        )
        
        task_id = str(uuid.uuid4())
        tasks[task_id] = {
            "task_id": task_id,
            "status": "pending",
            "progress": 10,
            "message": "已从对话创建任务...",
            "result": None,
        }
        task_id = __create_db_task(plan_req)
        background_tasks.add_task(run_task_in_background, task_id, plan_req)

    return {
        "can_proceed": extracted.can_proceed,
        "reply": extracted.reply,
        "extracted": extracted.model_dump(),
        "task_id": task_id,
    }   

# 2. 后台异步执行的任务函数
async def run_task_in_background(task_id: str, req: PlanRequest):
    import traceback
    try:
        # ① 刚开始：只把状态设为 running（此时还没有 result！）
        with sessionLocal() as db:
            task = db.query(TravelTask).filter(TravelTask.id == task_id).first()
            if task:
                task.status = "running"
                db.commit()
        set_task_progress(task_id, "running", 20, "已启动并行智能体团队....")


        def on_progress(pct: int, msg: str):
            set_task_progress(task_id, "running", pct, msg)

        # ② 真正跑多智能体，生成 result
        result = await asyncio.wait_for(
            asyncio.to_thread(
                run_travel_plan,
                req.destination,
                req.days,
                req.budget,
                req.user_prompt,
                on_progress,
            ),
            timeout=180.0,
        )

        # ③ 跑完了：这里才有 result，把结果和账单存入 PostgreSQL！
        with sessionLocal() as db:
            task = db.query(TravelTask).filter(TravelTask.id == task_id).first()
            if task:
                cost_info = result.get("cost_summary", {})
                task.status = "completed"
                task.result_json = result
                task.total_tokens = cost_info.get("total_tokens", 0)
                task.total_cost_cny = str(cost_info.get("cost_cny", 0))
                task.duration_seconds = int(round(cost_info.get("elapsed_seconds", 0)))
                db.commit()
        set_task_progress(task_id, "completed", 100, "🎉 所有专家规划完成！")

    except Exception as e:
        # 👇 关键！自动把完整报错堆栈写进 server.log 文件 + 打印到终端
        logger.exception(f"❌ 任务 {task_id} 后台执行崩溃")
        traceback.print_exc()
        err_msg = "规划超时，请稍后重试" if isinstance(e, asyncio.TimeoutError) else f"规划失败: {str(e)}"
        with sessionLocal() as db:
            task = db.query(TravelTask).filter(TravelTask.id == task_id).first()
            if task:
                task.status = "failed"
                task.error_msg = err_msg
                db.commit()
        set_task_progress(task_id, "failed", 0, err_msg)
        

# 3. Define api interface routes
@app.get("/health")
async def health():
    return {"status": "healthy", "storage": "PostgreSQL + Redis"}

@app.post("/plan", response_model=PlanResponse)
async def create_plan(req: PlanRequest, background_tasks: BackgroundTasks):
    task_id = __create_db_task(req)
    background_tasks.add_task(run_task_in_background, task_id, req)
    return PlanResponse(task_id=task_id, status="pending", message="已写入PostgreSQL并启动后台规划")

@app.get("/status/{task_id}", response_model=TaskStatus)
async def get_status(task_id: str):
    # 1. 先查 PostgreSQL 确认任务存在及最终态
    with sessionLocal() as db:
        task = db.query(TravelTask).filter(TravelTask.id == task_id).first()
        if not task:
            return HTTPException(status_code=404, detail="任务不存在 ")
        if task.status == "completed":
            return TaskStatus(
                task_id=task.id,
                status="completed",
                progress=100,
                message="🎉 规划完成！",
                result=task.result_json,
            )
        if task.status == "failed":
            return TaskStatus(
                task_id=task.id,
                status="failed",
                progress=0,
                message=task.error_msg or "规划失败",
                result=None,
            )
        db_status = task.status

     # 2. 如果任务还在跑，去 Redis 读毫秒级的实时节点进度！
    live = get_task_progress(task_id)
    if live:
        return TaskStatus(task_id=task_id, **live, result=None)
    return TaskStatus(task_id=task_id, status=db_status, progress=10, message="正在排队中...", result=None)

@app.get("/history")
async def get_history():
    """从 PostgreSQL 获取最近 20 条历史规划记录"""
    with sessionLocal() as db:
        rows = db.query(TravelTask).order_by(TravelTask.created_at.desc()).limit(20).all()
        return [
            {
                "task_id": r.id,
                "destination": r.destination,
                "days": r.days,
                "budget": r.budget,
                "status": r.status,
                "created_at": r.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for r in rows
        ]


from datetime import datetime, timedelta
from db import redis_client

@app.get("/metrics")
async def get_metrics():
    """系统运行监控与成本大盘"""
    # 1. 检测 Redis 心跳
    redis_ok = False
    try:
        redis_ok = bool(redis_client.ping())
    except Exception:
        pass

    # 2. 统计 PostgreSQL 业务指标与卡死任务
    with sessionLocal() as db:
        tasks_all = db.query(TravelTask).all()

    total = len(tasks_all)
    completed = sum(1 for t in tasks_all if t.status == "completed")
    failed = sum(1 for t in tasks_all if t.status == "failed")
    # 超过3分钟还停在 pending/running，视为疑似卡死/僵尸任务！
    stuck_threshold = datetime.now() - timedelta(minutes=3)
    stuck_tasks = [
        t.id for t in tasks_all
        if t.status in ("pending", "running") and t.created_at < stuck_threshold
    ]
    total_tokens = sum(t.total_tokens or 0 for t in tasks_all)
    total_cost = round(sum(float(t.total_cost_cny or 0) for t in tasks_all), 4)

    return {
        "dependencies": {
            "postgresql": "up",
            "redis": "up" if redis_ok else "down",
        },
        "tasks": {
            "total": total,
            "completed": completed,
            "failed": failed,
            "success_rate": f"{(completed / total * 100):.1f}%" if total else "0%",
            "stuck_tasks_count": len(stuck_tasks),  # 👈 一旦大于0说明有任务卡死了！
            "stuck_task_ids": stuck_tasks,
        },
        "finops": {
            "total_tokens_used": total_tokens,
            "total_cost_cny": f"¥{total_cost}",
        },
    }

if __name__ =="__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)