"""
Scheduler Agent – autonomous background jobs using APScheduler.
Proactively assists users with:
- Daily morning briefings (9 AM) → Google Chat + Telegram
- Overdue task alerts (every 2 hours) → Google Chat + Telegram
- Weekly productivity summaries (Friday 5 PM) → Google Chat + Telegram
"""
import logging
from datetime import date

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from backend.config import get_settings
from backend.database import get_db_context
from backend.services import task_service

logger = logging.getLogger(__name__)
settings = get_settings()

# Registered send functions — set at startup by main.py
_telegram_sender = None   # async fn(telegram_id: str, text: str)
_google_chat_space = None  # Google Chat space name for proactive messages


def set_telegram_sender(func):
    """Register the Telegram send function."""
    global _telegram_sender
    _telegram_sender = func


def set_google_chat_space(space_name: str):
    """Register the Google Chat space name for proactive messages."""
    global _google_chat_space
    _google_chat_space = space_name


async def _send_all_channels(text: str):
    """Broadcast a message to all configured channels."""
    # Google Chat (proactive)
    if _google_chat_space:
        try:
            from backend.google_chat.bot import send_proactive_message
            await send_proactive_message(_google_chat_space, text)
        except Exception as e:
            logger.warning("Google Chat send failed: %s", e)

    # Telegram
    if _telegram_sender:
        with get_db_context() as db:
            users = task_service.get_all_active_telegram_users(db)
        for user in users:
            try:
                await _telegram_sender(user.telegram_id, text)
            except Exception as e:
                logger.warning("Telegram send to %s failed: %s", user.telegram_id, e)


# ─────────────────────────────────────────────
#  Job: Daily Morning Briefing (9 AM)
# ─────────────────────────────────────────────

async def daily_morning_briefing():
    logger.info("[Scheduler] Running daily morning briefing...")
    today = date.today().isoformat()

    with get_db_context() as db:
        overdue = task_service.get_overdue_tasks(db)
        focus = task_service.get_focus_tasks(db)
        stats = task_service.get_task_stats(db)

    lines = [
        f"🌅 *Good morning! Daily Briefing — {today}*\n",
        f"📊 Overview: {stats['total']} tasks | {stats['todo']} to-do | {stats['done']} done\n",
    ]

    if overdue:
        lines.append(f"⚠️ *{len(overdue)} Overdue Task(s):*")
        for t in overdue[:3]:
            lines.append(f"  🔴 #{t.id} {t.title} (due {t.due_date})")
        if len(overdue) > 3:
            lines.append(f"  ... and {len(overdue) - 3} more")
        lines.append("")

    if focus:
        lines.append("🎯 *Today's Focus:*")
        for i, t in enumerate(focus[:5], 1):
            emoji = {"urgent": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}.get(t.priority, "⚪")
            lines.append(f"  {i}. {emoji} #{t.id} {t.title}")
        lines.append("")
    else:
        lines.append("✨ No urgent tasks today. Great work staying on top of things!")

    lines.append("💬 Ask me anything about your tasks!")
    await _send_all_channels("\n".join(lines))


# ─────────────────────────────────────────────
#  Job: Overdue Task Alerts (every 2h)
# ─────────────────────────────────────────────

async def overdue_task_alert():
    logger.info("[Scheduler] Checking for overdue tasks...")
    with get_db_context() as db:
        overdue = task_service.get_overdue_tasks(db)

    if not overdue:
        return

    lines = [f"⏰ *Overdue Task Reminder — {len(overdue)} task(s) need attention:*\n"]
    for t in overdue[:5]:
        lines.append(f"🔴 #{t.id} *{t.title}* — Due: {t.due_date} | Assigned: {t.assigned_to or 'Unassigned'}")
    if len(overdue) > 5:
        lines.append(f"... and {len(overdue) - 5} more overdue tasks.")
    lines.append("\nPlease update or complete these tasks as soon as possible!")

    await _send_all_channels("\n".join(lines))


# ─────────────────────────────────────────────
#  Job: Weekly Productivity Summary (Friday 5 PM)
# ─────────────────────────────────────────────

async def weekly_summary():
    logger.info("[Scheduler] Running weekly productivity summary...")
    with get_db_context() as db:
        stats = task_service.get_task_stats(db)

    completion_rate = (
        round(stats["done"] / stats["total"] * 100) if stats["total"] > 0 else 0
    )
    health_emoji = "🟢" if completion_rate >= 70 else "🟡" if completion_rate >= 40 else "🔴"

    summary = (
        f"📊 *Weekly Productivity Summary*\n\n"
        f"Team performance this week:\n\n"
        f"✅ Completed: *{stats['done']}* tasks\n"
        f"🔵 Still To Do: *{stats['todo']}* tasks\n"
        f"🟡 In Progress: *{stats['in_progress']}* tasks\n"
        f"⚠️ Overdue: *{stats['overdue']}* tasks\n"
        f"🔴 High Priority Remaining: *{stats['high_priority']}* tasks\n\n"
        f"{health_emoji} Completion Rate: *{completion_rate}%*\n\n"
        f"{'Great job this week! Keep it up! 💪' if completion_rate >= 70 else 'Let\'s push harder next week! 🚀'}"
    )
    await _send_all_channels(summary)


# ─────────────────────────────────────────────
#  Scheduler factory
# ─────────────────────────────────────────────

def create_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()

    scheduler.add_job(
        daily_morning_briefing,
        CronTrigger(hour=settings.daily_briefing_hour, minute=settings.daily_briefing_minute),
        id="daily_briefing", name="Daily Morning Briefing", replace_existing=True,
    )
    scheduler.add_job(
        overdue_task_alert,
        IntervalTrigger(hours=settings.overdue_check_interval_hours),
        id="overdue_check", name="Overdue Task Alert", replace_existing=True,
    )
    scheduler.add_job(
        weekly_summary,
        CronTrigger(day_of_week="fri", hour=17, minute=0),
        id="weekly_summary", name="Weekly Productivity Summary", replace_existing=True,
    )

    return scheduler
