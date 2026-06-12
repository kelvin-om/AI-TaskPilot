"""
Google Chat Bot Handler – Primary Communication Platform.

Supports two modes:
1. SYNCHRONOUS (simple): Respond directly in the HTTP response body.
   - Works out-of-the-box; no credentials needed for receiving messages.
   - Used for all user-initiated commands.

2. ASYNC / PROACTIVE (advanced): Uses Google Chat REST API + service account.
   - Used by the Scheduler Agent to send daily briefings and overdue alerts.
   - Requires GOOGLE_SERVICE_ACCOUNT_JSON and GOOGLE_CHAT_SPACE_ID in .env

Google Chat sends POST requests to your webhook URL with this structure:
{
  "type": "MESSAGE",
  "message": { "text": "...", "sender": { "name": "...", "displayName": "..." } },
  "space": { "name": "spaces/XXXXX", "type": "DM" },
  "user": { "name": "users/XXXXX", "displayName": "..." }
}
"""
import json
import logging
from typing import Optional

import httpx

from backend.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

WELCOME_TEXT = """👋 *Welcome to AI TaskPilot!*

I'm your intelligent task management assistant. Talk to me naturally to manage your team's tasks.

*What I can do:*
📝 Create tasks — _"Create a high priority task for John to deploy the frontend by Friday"_
📋 List tasks — _"Show all pending tasks"_
✅ Complete tasks — _"Mark task #5 as completed"_
🔍 Search — _"Find the CRM deployment task"_
⚠️ Overdue — _"What are my overdue tasks?"_
🎯 Focus — _"What should I focus on today?"_
📊 Stats — _"Show task statistics"_

Just type naturally — I understand plain English! 🤖"""

HELP_TEXT = """*AI TaskPilot – Quick Reference*

*Creating Tasks:*
• Create a task for [name] to [action] by [date]
• Add high priority task: [title]
• Assign [task] to [person]

*Viewing Tasks:*
• Show all tasks / Show pending tasks
• Show tasks assigned to [name]
• Show high priority tasks

*Updating & Completing:*
• Mark task #[id] as done
• Update task #[id] priority to high
• Reassign task #[id] to [name]

*Finding Tasks:*
• Search for [keyword]
• What are my overdue tasks?
• What should I focus on today?

*Stats:* Show task statistics / Give me a summary"""


# ─────────────────────────────────────────────
#  Format helpers
# ─────────────────────────────────────────────

def make_text_response(text: str) -> dict:
    """Build a synchronous Google Chat text response."""
    return {"text": text}


def make_card_response(title: str, sections: list) -> dict:
    """Build a Google Chat card response (rich formatting)."""
    return {
        "cardsV2": [{
            "cardId": "taskpilot-card",
            "card": {
                "header": {
                    "title": title,
                    "subtitle": "AI-TaskPilot",
                    "imageUrl": "https://fonts.gstatic.com/s/i/productlogos/tasks_2021/v1/192px.svg",
                    "imageType": "CIRCLE",
                },
                "sections": sections,
            }
        }]
    }


def _stats_card(stats: dict) -> dict:
    """Build a stats card for Google Chat."""
    widgets = [
        {"decoratedText": {"text": f"📌 Total Tasks: <b>{stats['total']}</b>"}},
        {"decoratedText": {"text": f"🔵 To Do: <b>{stats['todo']}</b>"}},
        {"decoratedText": {"text": f"🟡 In Progress: <b>{stats['in_progress']}</b>"}},
        {"decoratedText": {"text": f"✅ Done: <b>{stats['done']}</b>"}},
        {"decoratedText": {"text": f"⚠️ Overdue: <b>{stats['overdue']}</b>"}},
        {"decoratedText": {"text": f"🔴 High Priority: <b>{stats['high_priority']}</b>"}},
    ]
    return make_card_response("📊 Task Statistics", [{"widgets": widgets}])


# ─────────────────────────────────────────────
#  Webhook message handler (synchronous mode)
# ─────────────────────────────────────────────

def handle_google_chat_event(payload: dict) -> dict:
    """
    Main handler for Google Chat webhook events.
    Called synchronously from the FastAPI route.
    Returns a dict that Google Chat renders as a response.
    """
    event_type = payload.get("type", "")

    # Bot added to space
    if event_type == "ADDED_TO_SPACE":
        space_type = payload.get("space", {}).get("type", "")
        if space_type == "DM":
            return make_text_response(WELCOME_TEXT)
        return make_text_response(
            "👋 Thanks for adding AI-TaskPilot! "
            "Mention me with @AI-TaskPilot followed by your task request."
        )

    # Bot removed
    if event_type == "REMOVED_FROM_SPACE":
        logger.info("Bot removed from space: %s", payload.get("space", {}).get("name"))
        return {}

    # Regular message
    if event_type == "MESSAGE":
        message = payload.get("message", {})
        text = message.get("text", "").strip()
        sender = message.get("sender", {})
        user_display = sender.get("displayName", "User")
        user_id = sender.get("name", "google_chat_user")  # e.g. "users/12345"
        space_name = payload.get("space", {}).get("name", "")

        # Strip bot mention (@AI-TaskPilot) if present
        if text.startswith("@"):
            parts = text.split(" ", 1)
            text = parts[1].strip() if len(parts) > 1 else ""

        if not text:
            return make_text_response("How can I help you? Type `help` for examples.")

        text_lower = text.lower()

        # ─── Built-in commands ──────────────────
        if text_lower in ("help", "/help"):
            return make_text_response(HELP_TEXT)

        if text_lower in ("stats", "/stats", "statistics"):
            from backend.database import get_db_context
            from backend.services import task_service
            with get_db_context() as db:
                stats = task_service.get_task_stats(db)
            return _stats_card(stats)

        if text_lower in ("hi", "hello", "hey", "/start", "start"):
            return make_text_response(WELCOME_TEXT)

        if text_lower == "clear":
            from backend.agents.memory_agent import clear_history
            clear_history(user_id)
            return make_text_response("🗑️ Your conversation history has been cleared!")

        # ─── AI Agent pipeline ──────────────────
        try:
            from backend.agents.orchestrator import process_message
            result = process_message(user_message=text, user_id=user_id)
            response_text = result.get("response", "I couldn't process that request.")
            # Google Chat uses basic HTML-like formatting (bold with *)
            return make_text_response(response_text)
        except Exception as e:
            logger.error("Error in Google Chat handler: %s", e, exc_info=True)
            return make_text_response(
                "❌ I encountered an error. Please try again or check the backend logs."
            )

    # Unknown event type
    logger.warning("Unknown Google Chat event type: %s", event_type)
    return {}


# ─────────────────────────────────────────────
#  Proactive messaging (Async mode via REST API)
#  Used by Scheduler Agent for daily briefings
# ─────────────────────────────────────────────

async def send_proactive_message(space_name: str, text: str) -> bool:
    """
    Send a proactive message to a Google Chat space using the Chat REST API.
    Requires a service account with 'Chat API' scope enabled.

    space_name: e.g. "spaces/XXXXXX"
    """
    if not settings.google_service_account_json or not space_name:
        logger.warning(
            "Proactive Google Chat messages require GOOGLE_SERVICE_ACCOUNT_JSON "
            "and GOOGLE_CHAT_SPACE_ID in .env"
        )
        return False

    try:
        # Import Google auth only if configured (optional dependency)
        from google.oauth2 import service_account
        from google.auth.transport.requests import Request as GoogleAuthRequest

        SCOPES = ["https://www.googleapis.com/auth/chat.bot"]
        creds = service_account.Credentials.from_service_account_file(
            settings.google_service_account_json, scopes=SCOPES
        )
        creds.refresh(GoogleAuthRequest())
        token = creds.token

        url = f"https://chat.googleapis.com/v1/{space_name}/messages"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        body = {"text": text}

        async with httpx.AsyncClient() as client:
            resp = await client.post(url, headers=headers, json=body, timeout=10.0)
            if resp.is_success:
                logger.info("Proactive message sent to %s", space_name)
                return True
            logger.error("Failed to send proactive message: %s %s", resp.status_code, resp.text)
            return False

    except ImportError:
        logger.warning(
            "google-auth not installed. Run: pip install google-auth google-api-python-client"
        )
        return False
    except Exception as e:
        logger.error("Error sending proactive Google Chat message: %s", e)
        return False
