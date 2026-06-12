from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


# ─────────────────────────────────────────────
#  Task Schemas
# ─────────────────────────────────────────────

class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    assigned_to: Optional[str] = None
    created_by: Optional[str] = None
    priority: Optional[str] = "medium"
    due_date: Optional[str] = None
    tags: Optional[str] = None
    telegram_user_id: Optional[str] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    assigned_to: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    due_date: Optional[str] = None
    tags: Optional[str] = None


class TaskHistoryResponse(BaseModel):
    id: int
    field_changed: Optional[str]
    old_value: Optional[str]
    new_value: Optional[str]
    changed_by: Optional[str]
    changed_at: datetime

    class Config:
        from_attributes = True


class TaskResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    assigned_to: Optional[str]
    created_by: Optional[str]
    priority: str
    status: str
    due_date: Optional[str]
    tags: Optional[str]
    telegram_user_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    history: List[TaskHistoryResponse] = []

    class Config:
        from_attributes = True


# ─────────────────────────────────────────────
#  Agent Schemas
# ─────────────────────────────────────────────

class AgentRequest(BaseModel):
    query: str
    user_id: Optional[str] = "dashboard_user"


class AgentResponse(BaseModel):
    response: str
    intent: Optional[str] = None
    tasks: Optional[List[TaskResponse]] = None


# ─────────────────────────────────────────────
#  Stats Schema
# ─────────────────────────────────────────────

class TaskStats(BaseModel):
    total: int
    todo: int
    in_progress: int
    done: int
    overdue: int
    high_priority: int


# ─────────────────────────────────────────────
#  Telegram User Schema
# ─────────────────────────────────────────────

class TelegramUserResponse(BaseModel):
    telegram_id: str
    username: Optional[str]
    first_name: Optional[str]
    last_name: Optional[str]
    is_active: str
    registered_at: datetime

    class Config:
        from_attributes = True
