"""
Task Service – Business logic layer between routes and database.
"""
from datetime import datetime, date
from typing import List, Optional
from sqlalchemy.orm import Session

from backend.models import Task, TaskHistory, TelegramUser
from backend.schemas import TaskCreate, TaskUpdate


# ─────────────────────────────────────────────
#  Task CRUD
# ─────────────────────────────────────────────

def create_task(db: Session, task_data: TaskCreate) -> Task:
    task = Task(
        title=task_data.title,
        description=task_data.description,
        assigned_to=task_data.assigned_to,
        created_by=task_data.created_by,
        priority=(task_data.priority or "medium").lower(),
        status="todo",
        due_date=task_data.due_date,
        tags=task_data.tags,
        telegram_user_id=task_data.telegram_user_id,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def get_task(db: Session, task_id: int) -> Optional[Task]:
    return db.query(Task).filter(Task.id == task_id).first()


def get_tasks(
    db: Session,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    assigned_to: Optional[str] = None,
    skip: int = 0,
    limit: int = 200,
) -> List[Task]:
    q = db.query(Task)
    if status:
        q = q.filter(Task.status == status.lower())
    if priority:
        q = q.filter(Task.priority == priority.lower())
    if assigned_to:
        q = q.filter(Task.assigned_to.ilike(f"%{assigned_to}%"))
    return q.order_by(Task.created_at.desc()).offset(skip).limit(limit).all()


def update_task(db: Session, task_id: int, updates: TaskUpdate, changed_by: str = "system") -> Optional[Task]:
    task = get_task(db, task_id)
    if not task:
        return None

    update_data = updates.model_dump(exclude_unset=True)
    for field, new_val in update_data.items():
        old_val = getattr(task, field, None)
        if old_val != new_val:
            history_entry = TaskHistory(
                task_id=task_id,
                field_changed=field,
                old_value=str(old_val) if old_val is not None else None,
                new_value=str(new_val) if new_val is not None else None,
                changed_by=changed_by,
            )
            db.add(history_entry)
            setattr(task, field, new_val)

    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)
    return task


def complete_task(db: Session, task_id: int, changed_by: str = "system") -> Optional[Task]:
    return update_task(db, task_id, TaskUpdate(status="done"), changed_by)


def delete_task(db: Session, task_id: int) -> bool:
    task = get_task(db, task_id)
    if not task:
        return False
    db.delete(task)
    db.commit()
    return True


def search_tasks(db: Session, query: str) -> List[Task]:
    q = f"%{query}%"
    return (
        db.query(Task)
        .filter(
            Task.title.ilike(q)
            | Task.description.ilike(q)
            | Task.assigned_to.ilike(q)
            | Task.tags.ilike(q)
        )
        .order_by(Task.created_at.desc())
        .all()
    )


def get_overdue_tasks(db: Session) -> List[Task]:
    """Return tasks that are past due date and not done/cancelled."""
    today_str = date.today().isoformat()
    tasks = db.query(Task).filter(
        Task.status.notin_(["done", "cancelled"]),
        Task.due_date.isnot(None),
    ).all()
    overdue = []
    for t in tasks:
        try:
            if t.due_date and t.due_date < today_str:
                overdue.append(t)
        except Exception:
            pass
    return overdue


def get_task_stats(db: Session) -> dict:
    all_tasks = db.query(Task).all()
    today_str = date.today().isoformat()
    overdue = sum(
        1 for t in all_tasks
        if t.status not in ("done", "cancelled")
        and t.due_date
        and t.due_date < today_str
    )
    return {
        "total": len(all_tasks),
        "todo": sum(1 for t in all_tasks if t.status == "todo"),
        "in_progress": sum(1 for t in all_tasks if t.status == "in_progress"),
        "done": sum(1 for t in all_tasks if t.status == "done"),
        "overdue": overdue,
        "high_priority": sum(1 for t in all_tasks if t.priority in ("high", "urgent")),
    }


def get_focus_tasks(db: Session, user_id: Optional[str] = None) -> List[Task]:
    """Return top tasks to focus on today — overdue + due today, sorted by priority."""
    priority_order = {"urgent": 0, "high": 1, "medium": 2, "low": 3}
    today_str = date.today().isoformat()
    tasks = db.query(Task).filter(
        Task.status.notin_(["done", "cancelled"]),
    ).all()
    if user_id and user_id != "dashboard_user":
        tasks = [t for t in tasks if t.telegram_user_id == user_id or t.assigned_to]

    focus = [
        t for t in tasks
        if t.due_date and (t.due_date <= today_str)
    ]
    # fallback: highest priority pending tasks
    if not focus:
        focus = tasks

    focus.sort(key=lambda t: priority_order.get(t.priority, 99))
    return focus[:5]


# ─────────────────────────────────────────────
#  Telegram User management
# ─────────────────────────────────────────────

def get_or_create_telegram_user(db: Session, telegram_id: str, username: str = None,
                                first_name: str = None, last_name: str = None) -> TelegramUser:
    user = db.query(TelegramUser).filter(TelegramUser.telegram_id == str(telegram_id)).first()
    if not user:
        user = TelegramUser(
            telegram_id=str(telegram_id),
            username=username,
            first_name=first_name,
            last_name=last_name,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def get_all_active_telegram_users(db: Session) -> List[TelegramUser]:
    return db.query(TelegramUser).filter(TelegramUser.is_active == "true").all()
