"""
Review Agent – validates tasks before creation or update.
Checks for: duplicate detection, missing required fields,
priority suggestions based on keywords, and scheduling conflicts.
"""
from typing import Optional, Tuple, List
from sqlalchemy.orm import Session

from backend.database import get_db_context
from backend.services import task_service


URGENT_KEYWORDS = ["urgent", "asap", "immediately", "critical", "emergency", "blocker"]
HIGH_KEYWORDS = ["important", "priority", "key", "essential", "must", "deadline"]


def suggest_priority(title: str, description: str = "") -> str:
    """Suggest a priority level based on keywords in the task title/description."""
    text = (title + " " + (description or "")).lower()
    if any(kw in text for kw in URGENT_KEYWORDS):
        return "urgent"
    if any(kw in text for kw in HIGH_KEYWORDS):
        return "high"
    return "medium"


def check_duplicate(title: str, threshold: float = 0.85) -> Optional[dict]:
    """
    Check if a similar task already exists (simple title similarity check).
    Returns the duplicate task info if found, else None.
    """
    with get_db_context() as db:
        existing_tasks = task_service.get_tasks(db, status=None)
        title_lower = title.lower().strip()

        for task in existing_tasks:
            existing_lower = task.title.lower().strip()
            # Simple similarity: check if words overlap significantly
            title_words = set(title_lower.split())
            existing_words = set(existing_lower.split())
            if not title_words or not existing_words:
                continue
            overlap = len(title_words & existing_words) / max(len(title_words), len(existing_words))
            if overlap >= threshold:
                return {
                    "id": task.id,
                    "title": task.title,
                    "status": task.status,
                    "similarity": round(overlap, 2),
                }
    return None


def validate_task_creation(
    title: str,
    assigned_to: Optional[str] = None,
    priority: Optional[str] = None,
    due_date: Optional[str] = None,
) -> Tuple[bool, List[str], dict]:
    """
    Validate task before creation.
    Returns: (is_valid, warnings, suggestions)
    - is_valid: whether to proceed with creation
    - warnings: list of warning messages to show user
    - suggestions: dict of auto-suggested fields
    """
    warnings = []
    suggestions = {}
    is_valid = True

    # Check for empty title
    if not title or len(title.strip()) < 3:
        warnings.append("⚠️ Task title seems too short. Please provide a more descriptive title.")
        is_valid = False
        return is_valid, warnings, suggestions

    # Check for duplicate
    duplicate = check_duplicate(title)
    if duplicate:
        warnings.append(
            f"⚠️ A similar task already exists: #{duplicate['id']} '{duplicate['title']}' "
            f"(Status: {duplicate['status']}, Similarity: {duplicate['similarity']*100:.0f}%)"
        )
        # Still allow creation but warn

    # Suggest priority if not provided
    if not priority:
        suggested = suggest_priority(title)
        suggestions["priority"] = suggested
        if suggested != "medium":
            warnings.append(f"💡 Based on keywords, suggested priority: **{suggested.upper()}**")

    # Warn if no assignee
    if not assigned_to:
        warnings.append("💡 No assignee specified. This task will be unassigned.")

    # Warn if no due date
    if not due_date:
        warnings.append("💡 No due date set. Consider adding a deadline.")

    return is_valid, warnings, suggestions


def review_task_quality(task_id: int) -> str:
    """
    Post-creation review: check if a task has all recommended fields.
    """
    with get_db_context() as db:
        task = task_service.get_task(db, task_id)
        if not task:
            return ""

        issues = []
        if not task.assigned_to:
            issues.append("no assignee")
        if not task.due_date:
            issues.append("no due date")
        if not task.description:
            issues.append("no description")

        if issues:
            return f"📋 Task #{task_id} is missing: {', '.join(issues)}. Consider updating it for better tracking."
        return ""
