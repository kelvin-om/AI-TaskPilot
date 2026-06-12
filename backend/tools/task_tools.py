"""
LangChain tool definitions for the Task Management Agent.
Each tool wraps a task_service function and can be called by the LLM.
"""
from typing import Optional
from langchain_core.tools import tool

from backend.database import get_db_context
from backend.schemas import TaskCreate, TaskUpdate
from backend.services import task_service


@tool
def create_task(
    title: str,
    assigned_to: Optional[str] = None,
    priority: Optional[str] = "medium",
    due_date: Optional[str] = None,
    description: Optional[str] = None,
    created_by: Optional[str] = None,
    telegram_user_id: Optional[str] = None,
) -> str:
    """
    Create a new task. Use this when the user wants to add, create, or assign a new task.
    priority must be one of: low, medium, high, urgent.
    due_date format: YYYY-MM-DD.
    Returns a confirmation message with the task ID.
    """
    task_data = TaskCreate(
        title=title,
        assigned_to=assigned_to,
        created_by=created_by,
        priority=priority or "medium",
        due_date=due_date,
        description=description,
        telegram_user_id=telegram_user_id,
    )
    with get_db_context() as db:
        task = task_service.create_task(db, task_data)
        return (
            f"✅ Task created successfully!\n"
            f"• ID: #{task.id}\n"
            f"• Title: {task.title}\n"
            f"• Assigned to: {task.assigned_to or 'Unassigned'}\n"
            f"• Priority: {task.priority.capitalize()}\n"
            f"• Due: {task.due_date or 'No due date'}"
        )


@tool
def list_tasks(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    assigned_to: Optional[str] = None,
) -> str:
    """
    List tasks with optional filters. Use this when user asks to see, show, or list tasks.
    status options: todo, in_progress, done, cancelled.
    priority options: low, medium, high, urgent.
    """
    with get_db_context() as db:
        tasks = task_service.get_tasks(db, status=status, priority=priority, assigned_to=assigned_to)
        if not tasks:
            return "📭 No tasks found matching your criteria."

        lines = [f"📋 Found {len(tasks)} task(s):\n"]
        for t in tasks[:15]:  # limit output
            status_emoji = {"todo": "🔵", "in_progress": "🟡", "done": "✅", "cancelled": "❌"}.get(t.status, "⚪")
            priority_emoji = {"urgent": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}.get(t.priority, "⚪")
            lines.append(
                f"{status_emoji} #{t.id} {priority_emoji} **{t.title}**\n"
                f"   👤 {t.assigned_to or 'Unassigned'} | 📅 {t.due_date or 'No date'} | {t.status}"
            )
        return "\n".join(lines)


@tool
def update_task(
    task_id: int,
    title: Optional[str] = None,
    assigned_to: Optional[str] = None,
    priority: Optional[str] = None,
    status: Optional[str] = None,
    due_date: Optional[str] = None,
    description: Optional[str] = None,
) -> str:
    """
    Update an existing task by its ID. Use this when user wants to modify, change, reassign, or update a task.
    Only provide fields that need changing.
    status options: todo, in_progress, done, cancelled.
    """
    updates = TaskUpdate(
        title=title,
        assigned_to=assigned_to,
        priority=priority,
        status=status,
        due_date=due_date,
        description=description,
    )
    with get_db_context() as db:
        task = task_service.update_task(db, task_id, updates, changed_by="AI Agent")
        if not task:
            return f"❌ Task #{task_id} not found."
        return (
            f"✅ Task #{task.id} updated!\n"
            f"• Title: {task.title}\n"
            f"• Status: {task.status}\n"
            f"• Priority: {task.priority}\n"
            f"• Assigned to: {task.assigned_to or 'Unassigned'}"
        )


@tool
def complete_task(task_id: int) -> str:
    """
    Mark a task as completed/done. Use this when user says a task is done, finished, completed, or resolved.
    Requires the task ID number.
    """
    with get_db_context() as db:
        task = task_service.complete_task(db, task_id, changed_by="AI Agent")
        if not task:
            return f"❌ Task #{task_id} not found."
        return f"🎉 Task #{task.id} '{task.title}' marked as **Done**!"


@tool
def search_tasks(query: str) -> str:
    """
    Search tasks by keyword in title, description, tags, or assignee.
    Use when user wants to find a specific task by name or topic.
    """
    with get_db_context() as db:
        tasks = task_service.search_tasks(db, query)
        if not tasks:
            return f"🔍 No tasks found matching '{query}'."

        lines = [f"🔍 Search results for '{query}':\n"]
        for t in tasks[:10]:
            lines.append(
                f"• #{t.id} **{t.title}** ({t.status}) - {t.assigned_to or 'Unassigned'}"
            )
        return "\n".join(lines)


@tool
def get_overdue_tasks() -> str:
    """
    Get all overdue tasks (past their due date and not completed).
    Use when user asks about overdue, late, or missed tasks.
    """
    with get_db_context() as db:
        tasks = task_service.get_overdue_tasks(db)
        if not tasks:
            return "✨ Great news! No overdue tasks found."

        lines = [f"⚠️ {len(tasks)} overdue task(s):\n"]
        for t in tasks:
            lines.append(
                f"🔴 #{t.id} **{t.title}**\n"
                f"   Due: {t.due_date} | Assigned: {t.assigned_to or 'Unassigned'}"
            )
        return "\n".join(lines)


@tool
def get_focus_tasks(user_id: Optional[str] = None) -> str:
    """
    Get the most important tasks to focus on today — overdue or due today, sorted by priority.
    Use when user asks 'what should I focus on?', 'what to do today?', or 'what's my priority?'
    """
    with get_db_context() as db:
        tasks = task_service.get_focus_tasks(db, user_id)
        if not tasks:
            return "🎯 You're all caught up! No urgent tasks right now."

        lines = ["🎯 **Your Focus List for Today:**\n"]
        for i, t in enumerate(tasks, 1):
            priority_emoji = {"urgent": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}.get(t.priority, "⚪")
            lines.append(
                f"{i}. {priority_emoji} #{t.id} **{t.title}**\n"
                f"   Due: {t.due_date} | Assigned: {t.assigned_to or 'Unassigned'} | {t.priority.upper()}"
            )
        return "\n".join(lines)


@tool
def get_task_stats() -> str:
    """
    Get a summary/statistics of all tasks. Use when user asks for a summary, report, or overview.
    """
    with get_db_context() as db:
        stats = task_service.get_task_stats(db)
        return (
            f"📊 **Task Statistics**\n\n"
            f"📌 Total Tasks: {stats['total']}\n"
            f"🔵 To Do: {stats['todo']}\n"
            f"🟡 In Progress: {stats['in_progress']}\n"
            f"✅ Done: {stats['done']}\n"
            f"⚠️ Overdue: {stats['overdue']}\n"
            f"🔴 High Priority: {stats['high_priority']}"
        )


# All tools available to the Task Agent
ALL_TOOLS = [
    create_task,
    list_tasks,
    update_task,
    complete_task,
    search_tasks,
    get_overdue_tasks,
    get_focus_tasks,
    get_task_stats,
]
