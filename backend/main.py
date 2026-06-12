"""
AI-TaskPilot – Main FastAPI Application
Multi-Agent AI Task Management System
Primary Communication: Google Chat | Secondary: Telegram
"""
import logging
from contextlib import asynccontextmanager
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, Query, BackgroundTasks, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import get_db, engine
from backend.models import Base
from backend.schemas import (
    TaskCreate, TaskUpdate, TaskResponse, AgentRequest, AgentResponse, TaskStats
)
from backend.services import task_service
from backend.agents.orchestrator import process_message
from backend.agents.scheduler_agent import (
    create_scheduler, set_telegram_sender, set_google_chat_space
)
from backend.google_chat.bot import handle_google_chat_event
from backend.telegram.bot import handle_webhook as handle_telegram_webhook
from backend.telegram.bot import set_webhook as set_telegram_webhook
from backend.telegram.bot import send_message as telegram_send

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)
settings = get_settings()

scheduler = None


# ─────────────────────────────────────────────
#  Lifespan (startup / shutdown)
# ─────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    global scheduler

    # Create DB tables
    Base.metadata.create_all(bind=engine)
    logger.info("✅ Database tables created/verified")

    # Register scheduler senders
    set_telegram_sender(telegram_send)
    if settings.google_chat_space_id:
        set_google_chat_space(settings.google_chat_space_id)
        logger.info("✅ Google Chat space registered for proactive messages: %s",
                    settings.google_chat_space_id)

    # Start background scheduler
    scheduler = create_scheduler()
    scheduler.start()
    logger.info("✅ Scheduler started (daily briefings, overdue alerts, weekly summaries)")

    # Register Telegram webhook (optional secondary)
    if settings.telegram_bot_token and settings.telegram_webhook_url:
        ok = await set_telegram_webhook(settings.telegram_webhook_url)
        if ok:
            logger.info("✅ Telegram webhook registered: %s", settings.telegram_webhook_url)
        else:
            logger.warning("⚠️ Failed to register Telegram webhook")

    logger.info("🚀 AI-TaskPilot backend started!")
    logger.info("📡 Google Chat webhook → POST /webhook/google-chat")
    logger.info("📡 Telegram webhook   → POST /webhook/telegram")

    yield

    if scheduler and scheduler.running:
        scheduler.shutdown(wait=False)
    logger.info("👋 AI-TaskPilot backend shutting down")


# ─────────────────────────────────────────────
#  FastAPI App
# ─────────────────────────────────────────────

app = FastAPI(
    title="AI-TaskPilot",
    description=(
        "Multi-Agent AI Task Management System. "
        "Primary: Google Chat | Secondary: Telegram | Dashboard: React"
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────
#  System Routes
# ─────────────────────────────────────────────

@app.get("/", tags=["System"])
def root():
    return {
        "name": "AI-TaskPilot",
        "version": "1.0.0",
        "status": "running",
        "communication": {
            "primary": "Google Chat",
            "secondary": "Telegram",
        },
        "docs": "/docs",
        "webhooks": {
            "google_chat": "/webhook/google-chat",
            "telegram": "/webhook/telegram",
        }
    }


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "scheduler_running": scheduler.running if scheduler else False,
        "google_chat_configured": bool(settings.google_chat_space_id or settings.google_chat_verification_token),
        "telegram_configured": bool(settings.telegram_bot_token),
        "gemini_configured": bool(settings.gemini_api_key),
    }


# ─────────────────────────────────────────────
#  Google Chat Webhook (PRIMARY)
# ─────────────────────────────────────────────

@app.post("/webhook/google-chat", tags=["Google Chat"])
async def google_chat_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Primary Google Chat webhook endpoint.
    Google Chat sends POST requests here when users message the bot.

    Setup:
    1. Go to Google Cloud Console → APIs → Google Chat API
    2. Configure your app → Connection settings → HTTP endpoint URL
    3. Set URL to: https://your-domain.com/webhook/google-chat
    4. Enable 'MESSAGE' and 'ADDED_TO_SPACE' events

    The bot responds synchronously (returns JSON in the HTTP response),
    which is the simplest and most reliable mode for Google Chat bots.
    """
    payload = await request.json()
    logger.info("Google Chat event: type=%s", payload.get("type", "unknown"))

    # Optional: verify token
    if settings.google_chat_verification_token:
        token = request.headers.get("X-Goog-Verification-Token", "")
        if token != settings.google_chat_verification_token:
            raise HTTPException(status_code=403, detail="Invalid verification token")

    # Handle synchronously (Google Chat waits for response)
    response = handle_google_chat_event(payload)
    return response


# ─────────────────────────────────────────────
#  Telegram Webhook (SECONDARY / Optional)
# ─────────────────────────────────────────────

@app.post("/webhook/telegram", tags=["Telegram"])
async def telegram_webhook(update: dict, background_tasks: BackgroundTasks):
    """
    Optional secondary Telegram webhook.
    Processes Telegram updates asynchronously in background.
    """
    background_tasks.add_task(handle_telegram_webhook, update)
    return {"ok": True}


@app.post("/webhook/telegram/set", tags=["Telegram"])
async def register_telegram_webhook(webhook_url: str):
    """Manually register the Telegram webhook URL."""
    ok = await set_telegram_webhook(webhook_url)
    return {"success": ok, "webhook_url": f"{webhook_url}/webhook/telegram"}


# ─────────────────────────────────────────────
#  Task Routes
# ─────────────────────────────────────────────

@app.post("/tasks", response_model=TaskResponse, tags=["Tasks"])
def create_task(task: TaskCreate, db: Session = Depends(get_db)):
    """Create a new task directly (bypasses AI agent)."""
    return task_service.create_task(db, task)


@app.get("/tasks", response_model=List[TaskResponse], tags=["Tasks"])
def list_tasks(
    status: Optional[str] = Query(None, description="todo | in_progress | done | cancelled"),
    priority: Optional[str] = Query(None, description="low | medium | high | urgent"),
    assigned_to: Optional[str] = Query(None, description="Assignee name (partial match)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """List tasks with optional filters."""
    return task_service.get_tasks(
        db, status=status, priority=priority, assigned_to=assigned_to,
        skip=skip, limit=limit
    )


@app.get("/tasks/stats", response_model=TaskStats, tags=["Tasks"])
def get_stats(db: Session = Depends(get_db)):
    """Get task statistics for the dashboard."""
    return task_service.get_task_stats(db)


@app.get("/tasks/search", response_model=List[TaskResponse], tags=["Tasks"])
def search_tasks(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    """Full-text search across title, description, tags, assignee."""
    return task_service.search_tasks(db, q)


@app.get("/tasks/overdue", response_model=List[TaskResponse], tags=["Tasks"])
def get_overdue(db: Session = Depends(get_db)):
    """Get all overdue tasks (past due date, not done/cancelled)."""
    return task_service.get_overdue_tasks(db)


@app.get("/tasks/focus", response_model=List[TaskResponse], tags=["Tasks"])
def get_focus(db: Session = Depends(get_db)):
    """Get top 5 tasks to focus on today (overdue + due today, by priority)."""
    return task_service.get_focus_tasks(db)


@app.get("/tasks/{task_id}", response_model=TaskResponse, tags=["Tasks"])
def get_task(task_id: int, db: Session = Depends(get_db)):
    """Get a single task by ID including change history."""
    task = task_service.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task #{task_id} not found")
    return task


@app.put("/tasks/{task_id}", response_model=TaskResponse, tags=["Tasks"])
def update_task(task_id: int, updates: TaskUpdate, db: Session = Depends(get_db)):
    """Update task fields. Only include fields you want to change."""
    task = task_service.update_task(db, task_id, updates, changed_by="API")
    if not task:
        raise HTTPException(status_code=404, detail=f"Task #{task_id} not found")
    return task


@app.patch("/tasks/{task_id}/complete", response_model=TaskResponse, tags=["Tasks"])
def complete_task(task_id: int, db: Session = Depends(get_db)):
    """Mark a task as completed (status → done)."""
    task = task_service.complete_task(db, task_id, changed_by="API")
    if not task:
        raise HTTPException(status_code=404, detail=f"Task #{task_id} not found")
    return task


@app.delete("/tasks/{task_id}", tags=["Tasks"])
def delete_task(task_id: int, db: Session = Depends(get_db)):
    """Permanently delete a task and its history."""
    success = task_service.delete_task(db, task_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Task #{task_id} not found")
    return {"message": f"Task #{task_id} deleted successfully"}


# ─────────────────────────────────────────────
#  AI Agent Route
# ─────────────────────────────────────────────

@app.post("/agent", response_model=AgentResponse, tags=["AI Agent"])
async def run_agent(request: AgentRequest):
    """
    Main AI agent endpoint. Accepts natural language queries and routes
    through the full multi-agent pipeline:
    Memory → Planner (Gemini) → Review (if CREATE) → Task Agent → Memory Save
    """
    try:
        result = process_message(
            user_message=request.query,
            user_id=request.user_id or "dashboard_user",
        )
        return AgentResponse(
            response=result["response"],
            intent=result.get("intent"),
        )
    except Exception as e:
        logger.error("Agent error: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Agent processing failed")