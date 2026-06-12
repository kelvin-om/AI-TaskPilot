"""
Telegram Bot handler – processes incoming Telegram messages via webhook.
Formats responses and sends them back using the Bot API.
"""
import logging
import httpx
from typing import Optional

from backend.config import get_settings
from backend.database import get_db_context
from backend.services import task_service

logger = logging.getLogger(__name__)
settings = get_settings()

TELEGRAM_API = f"https://api.telegram.org/bot{settings.telegram_bot_token}"

WELCOME_MESSAGE = """👋 *Welcome to AI TaskPilot!*

I'm your intelligent task management assistant. You can talk to me naturally to manage your team's tasks.

*What I can do:*
📝 Create tasks
📋 List & filter tasks
✅ Complete tasks
🔍 Search tasks
⚠️ Show overdue tasks
🎯 Recommend what to focus on
📊 Show task statistics

*Example commands:*
• "Create a high priority task for John to deploy the frontend by Friday"
• "Show all pending tasks"
• "What should I focus on today?"
• "Mark task #5 as completed"
• "What are my overdue tasks?"
• "Assign API testing to Rahul"

Just type naturally — I'll understand! 🤖
"""

HELP_MESSAGE = """*AI TaskPilot Commands & Examples:*

*Creating Tasks:*
• Create a task for [name] to [action] by [date]
• Add high priority task: [title]
• Assign [task] to [person]

*Viewing Tasks:*
• Show all tasks
• Show pending tasks
• Show tasks assigned to [name]
• Show high priority tasks

*Updating Tasks:*
• Mark task #[id] as done
• Update task #[id] priority to high
• Reassign task #[id] to [name]

*Finding Tasks:*
• Search for [keyword]
• What are my overdue tasks?
• What should I focus on today?

*Stats:*
• Show task statistics
• Give me a summary

Type /clear to clear your conversation history.
"""


# ─────────────────────────────────────────────
#  Send functions
# ─────────────────────────────────────────────

async def send_message(chat_id: str, text: str, parse_mode: str = "Markdown") -> bool:
    """Send a message to a Telegram chat."""
    if not settings.telegram_bot_token:
        logger.warning("Telegram bot token not configured")
        return False

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{TELEGRAM_API}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": parse_mode,
                },
                timeout=10.0,
            )
            if not resp.is_success:
                logger.error(f"Telegram API error: {resp.status_code} {resp.text}")
                return False
            return True
    except Exception as e:
        logger.error(f"Failed to send Telegram message: {e}")
        return False


async def send_typing(chat_id: str) -> None:
    """Send typing indicator to Telegram."""
    try:
        async with httpx.AsyncClient() as client:
            await client.post(
                f"{TELEGRAM_API}/sendChatAction",
                json={"chat_id": chat_id, "action": "typing"},
                timeout=5.0,
            )
    except Exception:
        pass


# ─────────────────────────────────────────────
#  Webhook handler
# ─────────────────────────────────────────────

async def handle_webhook(update: dict) -> None:
    """
    Main Telegram webhook handler. Processes incoming updates.
    """
    message = update.get("message") or update.get("edited_message")
    if not message:
        return

    chat_id = str(message["chat"]["id"])
    user = message.get("from", {})
    telegram_id = str(user.get("id", chat_id))
    username = user.get("username")
    first_name = user.get("first_name", "")
    last_name = user.get("last_name", "")
    text = message.get("text", "").strip()

    if not text:
        return

    # Register/update user in database
    with get_db_context() as db:
        task_service.get_or_create_telegram_user(
            db, telegram_id=telegram_id,
            username=username, first_name=first_name, last_name=last_name
        )

    # Handle special commands
    if text.startswith("/start"):
        await send_message(chat_id, WELCOME_MESSAGE)
        return

    if text.startswith("/help"):
        await send_message(chat_id, HELP_MESSAGE)
        return

    if text.startswith("/clear"):
        from backend.agents.memory_agent import clear_history
        clear_history(telegram_id)
        await send_message(chat_id, "🗑️ Your conversation history has been cleared!")
        return

    if text.startswith("/stats"):
        with get_db_context() as db:
            stats = task_service.get_task_stats(db)
        stats_msg = (
            f"📊 *Task Statistics*\n\n"
            f"📌 Total: {stats['total']}\n"
            f"🔵 To Do: {stats['todo']}\n"
            f"🟡 In Progress: {stats['in_progress']}\n"
            f"✅ Done: {stats['done']}\n"
            f"⚠️ Overdue: {stats['overdue']}\n"
            f"🔴 High Priority: {stats['high_priority']}"
        )
        await send_message(chat_id, stats_msg)
        return

    # Send typing indicator
    await send_typing(chat_id)

    # Process through the AI agent pipeline
    try:
        from backend.agents.orchestrator import process_message
        result = process_message(user_message=text, user_id=telegram_id)
        response = result.get("response", "I couldn't process that request.")

        # Format response for Telegram (ensure markdown is safe)
        await send_message(chat_id, response)

    except Exception as e:
        logger.error(f"Error processing Telegram message: {e}", exc_info=True)
        await send_message(
            chat_id,
            "❌ I encountered an error processing your request. Please try again."
        )


async def set_webhook(webhook_url: str) -> bool:
    """Register the webhook URL with Telegram."""
    if not settings.telegram_bot_token:
        return False
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{TELEGRAM_API}/setWebhook",
                json={"url": f"{webhook_url}/webhook/telegram"},
                timeout=10.0,
            )
            data = resp.json()
            logger.info(f"Webhook set: {data}")
            return data.get("ok", False)
    except Exception as e:
        logger.error(f"Failed to set webhook: {e}")
        return False


async def delete_webhook() -> bool:
    """Remove the Telegram webhook."""
    if not settings.telegram_bot_token:
        return False
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{TELEGRAM_API}/deleteWebhook", timeout=10.0)
            return resp.json().get("ok", False)
    except Exception:
        return False
