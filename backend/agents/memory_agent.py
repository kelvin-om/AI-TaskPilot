"""
Memory Agent – stores and retrieves per-user conversation history from SQLite.
Provides rolling context (last N turns) to other agents.
"""
from typing import List, Tuple
from sqlalchemy.orm import Session

from backend.models import Conversation
from backend.database import get_db_context

MAX_HISTORY_TURNS = 6  # last 6 messages (3 human + 3 AI)


def save_turn(user_id: str, human_message: str, ai_response: str) -> None:
    """Save a conversation turn (human + AI) to the database."""
    with get_db_context() as db:
        db.add(Conversation(user_id=user_id, role="human", content=human_message))
        db.add(Conversation(user_id=user_id, role="ai", content=ai_response))


def get_conversation_history(user_id: str) -> List[Tuple[str, str]]:
    """
    Retrieve the last N conversation turns for a user.
    Returns a list of (role, content) tuples.
    """
    with get_db_context() as db:
        rows = (
            db.query(Conversation)
            .filter(Conversation.user_id == user_id)
            .order_by(Conversation.created_at.desc())
            .limit(MAX_HISTORY_TURNS)
            .all()
        )
        rows.reverse()
        return [(r.role, r.content) for r in rows]


def format_history_for_prompt(user_id: str) -> str:
    """Format conversation history as a readable string for LLM context."""
    history = get_conversation_history(user_id)
    if not history:
        return ""
    lines = ["Recent conversation history:"]
    for role, content in history:
        label = "User" if role == "human" else "Assistant"
        lines.append(f"{label}: {content}")
    return "\n".join(lines)


def clear_history(user_id: str) -> None:
    """Clear all conversation history for a user."""
    with get_db_context() as db:
        db.query(Conversation).filter(Conversation.user_id == user_id).delete()
