import os
import json
from datetime import datetime
from typing import Optional, Dict, Any

import redis
from dotenv import load_dotenv
from sqlalchemy import create_engine, Column, String, Integer, Text, DateTime, JSON
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

# ================= 1. PostgreSQL 配置与数据表 =================
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://travel_user:travel_pass@127.0.0.1:5432/travel_db",
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
sessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class TravelTask(Base):
    """postgreSQL 任务历史表"""
    __tablename__ = "travel_tasks"

    id = Column(String(64), primary_key=True, index=True)
    destination = Column(String(100), nullable=False)
    days = Column(Integer, nullable=False)
    budget = Column(String(100), nullable=False)
    user_prompt = Column(Text, default="无特殊要求")
    status = Column(String(32), default="pending")       # pending / running / completed / failed
    result_json = Column(JSON, nullable=True)            # Postgres 原生支持存 JSON！
    error_msg = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.now)
    # 新增成本监控字段
    total_tokens = Column(Integer, default=0)         # 总消耗 Token 数量
    total_cost_cny = Column(String(32), default="0")  # 折算人民币（元）
    duration_seconds = Column(Integer, default=0)     # 整个多智能体运行耗时(秒)


def init_db():
    """自动建表（如果表不存在）"""
    Base.metadata.create_all(bind=engine)


# ================= 2. Redis 客户端与读写工具 =================
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)


def set_task_progress(task_id: str, status: str, progress: int, message: str):
    """把实时进度写入 Redis（1小时后自动过期清理）"""
    try:
        payload = json.dumps({"status": status, "progress": progress, "message": message}, ensure_ascii=False)
        redis_client.setex(f"task_progress:{task_id}", 3600, payload)
    except Exception:
        pass  # Redis 偶发波动时不影响主流程


def get_task_progress(task_id: str) -> Optional[Dict[str, Any]]:
    """从 Redis 读取实时进度"""
    try:
        raw = redis_client.get(f"task_progress:{task_id}")
        return json.loads(raw) if raw else None
    except Exception:
        return None


def get_cached_weather(city: str) -> Optional[str]:
    """从 Redis 读取天气缓存"""
    try:
        return redis_client.get(f"weather:{city}")
    except Exception:
        return None


def set_cached_weather(city: str, weather_text: str, ttl: int = 10800):
    """把天气存入 Redis，默认缓存 3 小时（10800秒）"""
    try:
        redis_client.setex(f"weather:{city}", ttl, weather_text)
    except Exception:
        pass