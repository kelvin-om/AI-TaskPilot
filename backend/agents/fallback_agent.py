"""
Fallback Agent – rule-based intent parser and task executor.
Used when Gemini API is unavailable (quota, wrong key, network issues).
Handles all common task queries via keyword matching — no LLM needed.
"""
import re
from typing import Dict, Any, Tuple

from backend.database import get_db_context
from backend.schemas import TaskCreate, TaskUpdate
from backend.services import task_service


# ─────────────────────────────────────────────
#  Keyword-based intent detection
# ─────────────────────────────────────────────

def detect_intent(message: str) -> Tuple[str, Dict[str, Any]]:
    """
    Detect intent from user message using keyword matching.
    Returns (intent, entities) tuple.
    """
    msg = message.lower().strip()
    entities = {}

    # COMPLETE_TASK — "mark task #4 as done", "complete task 4", "finish #3"
    m = re.search(r"(?:complete|done|finish|mark|close|resolve).*?#?(\d+)", msg)
    if m:
        entities["task_id"] = int(m.group(1))
        return "COMPLETE_TASK", entities

    # UPDATE_TASK — "update task #2", "reassign task 3 to John"
    m = re.search(r"(?:update|change|reassign|reschedule|edit|modify).*?#?(\d+)", msg)
    if m:
        entities["task_id"] = int(m.group(1))
        return "UPDATE_TASK", entities

    # CREATE_TASK — "create a task", "add task", "assign"
    if any(w in msg for w in ["create", "add task", "new task", "assign", "make a task"]):
        return "CREATE_TASK", entities

    # GET_STATS — "stats", "summary", "overview", "how many"
    if any(w in msg for w in ["stat", "summary", "overview", "report", "how many", "count"]):
        return "GET_STATS", entities

    # GET_OVERDUE — "overdue", "late", "missed", "past due"
    if any(w in msg for w in ["overdue", "late", "missed", "past due", "behind"]):
        return "GET_OVERDUE", entities

    # GET_FOCUS — "focus", "today", "priority", "what should i", "what to do"
    if any(w in msg for w in ["focus", "today", "priority", "what should", "what to do", "most important", "urgent"]):
        return "GET_FOCUS", entities

    # SEARCH_TASKS — "find", "search", "look for"
    if any(w in msg for w in ["find", "search", "look for", "locate"]):
        # Extract search query after keyword
        m = re.search(r"(?:find|search|look for|locate)\s+(?:task[s]?\s+)?(.+)", msg)
        if m:
            entities["search_query"] = m.group(1).strip()
        return "SEARCH_TASKS", entities

    # LIST_TASKS — "show", "list", "pending", "todo", "in progress", "done"
    if any(w in msg for w in ["show", "list", "pending", "todo", "to do", "in progress", "done", "all task", "my task", "get task"]):
        # Detect status filter
        if any(w in msg for w in ["pending", "todo", "to do"]):
            entities["status"] = "todo"
        elif any(w in msg for w in ["in progress", "doing", "working"]):
            entities["status"] = "in_progress"
        elif "done" in msg or "complet" in msg:
            entities["status"] = "done"
        # Detect priority filter
        if "urgent" in msg:
            entities["priority"] = "urgent"
        elif "high" in msg:
            entities["priority"] = "high"
        return "LIST_TASKS", entities

    # Default — try listing all tasks
    return "LIST_TASKS", entities


# ─────────────────────────────────────────────
#  Fallback execution
# ─────────────────────────────────────────────

def run_fallback_agent(user_message: str, user_id: str = "system") -> str:
    """
    Execute task operations using pure rule-based logic (no LLM).
    Returns a formatted natural language response.
    """
    intent, entities = detect_intent(user_message)

    try:
        with get_db_context() as db:

            # ── LIST TASKS ──────────────────────────────
            if intent == "LIST_TASKS":
                status = entities.get("status")
                priority = entities.get("priority")
                tasks = task_service.get_tasks(db, status=status, priority=priority)

                if not tasks:
                    label = status or "any"
                    return f"📭 No tasks found with status: {label}."

                status_label = f" ({status})" if status else ""
                lines = [f"📋 **{len(tasks)} Task(s){status_label}:**\n"]
                for t in tasks[:15]:
                    s_emoji = {"todo": "🔵", "in_progress": "🟡", "done": "✅", "cancelled": "❌"}.get(t.status, "⚪")
                    p_emoji = {"urgent": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}.get(t.priority, "⚪")
                    lines.append(
                        f"{s_emoji} **#{t.id}** {p_emoji} {t.title}\n"
                        f"   👤 {t.assigned_to or 'Unassigned'} | 📅 {t.due_date or 'No date'} | {t.status}"
                    )
                if len(tasks) > 15:
                    lines.append(f"\n_...and {len(tasks) - 15} more tasks_")
                return "\n".join(lines)

            # ── GET STATS ───────────────────────────────
            elif intent == "GET_STATS":
                stats = task_service.get_task_stats(db)
                return (
                    f"📊 **Task Statistics**\n\n"
                    f"📌 Total: **{stats['total']}** tasks\n"
                    f"🔵 To Do: **{stats['todo']}**\n"
                    f"🟡 In Progress: **{stats['in_progress']}**\n"
                    f"✅ Done: **{stats['done']}**\n"
                    f"⚠️ Overdue: **{stats['overdue']}**\n"
                    f"🔴 High Priority: **{stats['high_priority']}**"
                )

            # ── GET OVERDUE ─────────────────────────────
            elif intent == "GET_OVERDUE":
                tasks = task_service.get_overdue_tasks(db)
                if not tasks:
                    return "✨ Great news! No overdue tasks found."
                lines = [f"⚠️ **{len(tasks)} Overdue Task(s):**\n"]
                for t in tasks:
                    lines.append(
                        f"🔴 **#{t.id}** {t.title}\n"
                        f"   Due: {t.due_date} | Assigned: {t.assigned_to or 'Unassigned'}"
                    )
                return "\n".join(lines)

            # ── GET FOCUS ───────────────────────────────
            elif intent == "GET_FOCUS":
                tasks = task_service.get_focus_tasks(db)
                if not tasks:
                    return "🎯 You're all caught up! No urgent tasks right now."
                lines = ["🎯 **Your Focus List for Today:**\n"]
                for i, t in enumerate(tasks, 1):
                    p_emoji = {"urgent": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}.get(t.priority, "⚪")
                    lines.append(
                        f"{i}. {p_emoji} **#{t.id}** {t.title}\n"
                        f"   Due: {t.due_date} | {t.priority.upper()}"
                    )
                return "\n".join(lines)

            # ── SEARCH TASKS ────────────────────────────
            elif intent == "SEARCH_TASKS":
                query = entities.get("search_query") or user_message
                tasks = task_service.search_tasks(db, query)
                if not tasks:
                    return f"🔍 No tasks found matching **'{query}'**."
                lines = [f"🔍 **Search results for '{query}':**\n"]
                for t in tasks[:10]:
                    lines.append(f"• **#{t.id}** {t.title} ({t.status}) — {t.assigned_to or 'Unassigned'}")
                return "\n".join(lines)

            # ── COMPLETE TASK ───────────────────────────
            elif intent == "COMPLETE_TASK":
                task_id = entities.get("task_id")
                if not task_id:
                    return "❓ Which task would you like to complete? Please say the task ID (e.g. 'complete task #4')."
                task = task_service.complete_task(db, task_id, changed_by="Chat Bot")
                if not task:
                    return f"❌ Task #{task_id} not found."
                return f"🎉 Task **#{task.id}** '{task.title}' marked as **Done**!"

            # ── CREATE TASK ─────────────────────────────
            elif intent == "CREATE_TASK":
                return (
                    "📝 To create a task, please use the **+ New Task** button at the top of the dashboard, "
                    "or tell me the details:\n\n"
                    "_Example: 'Create a high priority task for John to deploy the backend by Friday'_\n\n"
                    "Or click **+ New Task** in the top right corner for a quick form!"
                )

            else:
                # Generic helpful response
                tasks = task_service.get_tasks(db, status="todo")
                stats = task_service.get_task_stats(db)
                return (
                    f"👋 Hi! I'm **TaskPilot AI**. Here's a quick overview:\n\n"
                    f"📊 **{stats['total']}** total tasks | **{stats['todo']}** pending | **{stats['overdue']}** overdue\n\n"
                    f"**I can help you:**\n"
                    f"• 'Show pending tasks'\n"
                    f"• 'What should I focus on today?'\n"
                    f"• 'Show overdue tasks'\n"
                    f"• 'Task statistics'\n"
                    f"• 'Complete task #4'\n"
                    f"• 'Search for deploy tasks'"
                )

    except Exception as e:
        print(f"[FallbackAgent] Error: {e}")
        return "❌ Sorry, something went wrong. Please try again."
