# AI-TaskPilot 🚀

**Multi-Agent AI Task Management System** — A production-quality system that bridges natural language chat (**Google Chat** as primary) with intelligent task management, powered by Google Gemini and a LangGraph multi-agent pipeline.

---

## 🏗️ Architecture

> See [ARCHITECTURE.md](./ARCHITECTURE.md) for the full architecture design, agent interaction diagrams, and HiDevs Architecture Copilot evaluation.

```
Google Chat (Primary)     Telegram (Secondary)    React Dashboard
        │                        │                      │
        └──────────────┬──────────────────────────────┘
                       ▼
              FastAPI Backend (Python)
                       │
                       ▼
         LangGraph Orchestrator (StateGraph)
          ┌────────────────────────────────┐
          │  Memory → Planner → Review →   │
          │  Task Agent → Memory Save      │
          └────────────────────────────────┘
                  │              │
          LangChain Tools    APScheduler
          (8 CRUD + AI)      (Autonomous)
                  │
           SQLite Database
```

## 🤖 Multi-Agent Design

| Agent | Technology | Responsibility |
|-------|-----------|----------------|
| **Orchestrator** | LangGraph StateGraph | Routes messages through the pipeline |
| **Planner Agent** | Gemini 2.0 Flash | Extracts intent + entities from natural language |
| **Task Management Agent** | LangChain + Gemini | Executes CRUD via 8 tool calls |
| **Review Agent** | Rule-based + LLM | Duplicate detection, validation, priority suggestion |
| **Memory Agent** | SQLite | Per-user conversation history (last 6 turns) |
| **Scheduler Agent** | APScheduler | Daily briefings, overdue alerts, weekly summaries |

---

## ✨ Features

### Google Chat Integration (Primary)
- Natural language task management via Google Chat bot
- Synchronous HTTP bot (responds directly in the HTTP response — no polling)
- Mentions: `@AI-TaskPilot create a task for John to...`
- Proactive messages: daily briefings + overdue alerts sent to your space
- Rich card responses for statistics

### Task Management (8 AI Tools)
- 📝 Create tasks with natural language
- 📋 List & filter by status/priority/assignee
- ✅ Complete tasks
- 🔍 Full-text search (title, description, tags, assignee)
- ⚠️ Overdue task detection
- 🎯 Focus recommendations (top tasks for today)
- 🔄 Update/reassign/reprioritize
- 📊 Statistics & summaries

### Autonomous Assistance
- 🌅 Daily morning briefing (9 AM) — sent to Google Chat + Telegram
- ⏰ Overdue alerts (every 2 hours)
- 📊 Weekly productivity summary (Friday 5 PM)
- 💡 Smart priority suggestions based on keywords
- 🔍 Duplicate task detection before creation

### Dashboard
- Kanban board (Todo / In Progress / Done / Cancelled)
- Real-time stats panel
- Search + multi-filter bar
- Task detail modal with change history
- Embedded AI chat widget
- Auto-refresh every 30 seconds

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | FastAPI (Python) |
| LLM | Google Gemini 2.0 Flash |
| Agent Framework | LangGraph + LangChain |
| Database | SQLite (SQLAlchemy ORM) |
| **Primary Chat** | **Google Chat HTTP Bot** |
| Secondary Chat | Telegram Bot API |
| Background Jobs | APScheduler |
| Frontend | React + Vite |
| Frontend Styling | Vanilla CSS (dark glassmorphism) |

---

## 🚀 Setup & Running

### Prerequisites
- Python 3.10+
- Node.js 18+
- Google Gemini API key

### 1. Install Dependencies

```bash
# Backend
pip install -r requirements.txt

# Frontend
cd frontend && npm install
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your API keys (see .env.example for full instructions)
```

**Minimum required** (for dashboard + agent without chat):
```
GEMINI_API_KEY=your_key_here
```

### 3. Run Locally

```bash
# Terminal 1 – Backend
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2 – Frontend
cd frontend && npm run dev
```

- **Dashboard**: http://localhost:5173
- **API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

---

## 📡 Google Chat Setup (Primary)

### Step 1: Create a Google Chat App

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create/select a project
3. Enable **Google Chat API** (APIs & Services → Library)
4. Go to **APIs & Services → Google Chat API → Configuration**

### Step 2: Configure the App

```
App name: AI-TaskPilot
Avatar URL: https://fonts.gstatic.com/s/i/productlogos/tasks_2021/v1/192px.svg
Description: Multi-Agent AI Task Management System

Connection settings:
  ✅ HTTP endpoint URL: https://your-domain.com/webhook/google-chat
  (Use ngrok for local: ngrok http 8000, then use the https URL)

Events to receive:
  ✅ MESSAGE
  ✅ ADDED_TO_SPACE
  ✅ REMOVED_FROM_SPACE
```

### Step 3: Expose Your Backend

```bash
# Install ngrok: https://ngrok.com/download
ngrok http 8000
# Copy the https URL (e.g. https://abc123.ngrok.io)
# Set in Google Cloud Console as the HTTP endpoint
```

### Step 4: Test in Google Chat

1. Open Google Chat
2. Add **AI-TaskPilot** app to a DM or space
3. Send a message: `Create a high priority task for John to deploy frontend by Friday`

### Step 5: Enable Proactive Messages (Optional)

For the scheduler to send daily briefings to your Google Chat space:

```bash
# Create a service account
# Google Cloud → IAM → Service Accounts → Create
# Grant "Chat API Webhooks" or "Chat Bot" role
# Download JSON key → save as service-account.json

# Update .env:
GOOGLE_SERVICE_ACCOUNT_JSON=./service-account.json
GOOGLE_CHAT_SPACE_ID=spaces/XXXXXXXXX  # from your space URL
```

---

## 📱 Telegram Setup (Optional Secondary)

```bash
# 1. Message @BotFather → /newbot
# 2. Copy token to .env:
TELEGRAM_BOT_TOKEN=your_token

# 3. Expose with ngrok:
TELEGRAM_WEBHOOK_URL=https://your-ngrok-url.ngrok.io

# Webhook auto-registers on backend startup
```

---

## 💬 Example Interactions

```
You: Create a high priority task for John to deploy the frontend by Friday
Bot: ✅ Task created!
     • ID: #1 | Title: Deploy the frontend
     • Assigned to: John | Priority: High | Due: 2026-06-13

You: Show all pending tasks
Bot: 📋 Found 4 task(s):
     🔵 #3 🟡 Write unit tests — 👤 Sarah | 📅 Jun 15
     🔵 #4 🔴 Fix CRM bug — 👤 John | 📅 Overdue
     ...

You: What should I focus on today?
Bot: 🎯 Your Focus List for Today:
     1. 🔴 #4 Fix CRM deployment bug (URGENT)
     2. 🟠 #1 Deploy the frontend (HIGH)

You: Mark task #4 as completed
Bot: 🎉 Task #4 'Fix CRM deployment bug' marked as Done!

You: What are my overdue tasks?
Bot: ⚠️ 2 overdue task(s):
     🔴 #4 Fix CRM deployment bug — Due: Jun 10
     🔴 #8 Review security audit — Due: Jun 9
```

---

## 📁 Project Structure

```
AI-TaskPilot/
├── backend/
│   ├── main.py                    # FastAPI app + all routes
│   ├── config.py                  # Settings from .env
│   ├── database.py                # SQLAlchemy + session management
│   ├── models.py                  # Task, TaskHistory, Conversation, TelegramUser
│   ├── schemas.py                 # Pydantic request/response models
│   ├── google_chat/
│   │   └── bot.py                 # ★ Google Chat webhook handler (PRIMARY)
│   ├── telegram/
│   │   └── bot.py                 # Telegram webhook handler (secondary)
│   ├── agents/
│   │   ├── orchestrator.py        # LangGraph StateGraph
│   │   ├── planner_agent.py       # Intent parsing (Gemini LLM)
│   │   ├── task_agent.py          # Tool-using executor (Gemini + LangChain)
│   │   ├── review_agent.py        # Validation + duplicate detection
│   │   ├── memory_agent.py        # SQLite conversation history
│   │   └── scheduler_agent.py     # APScheduler autonomous jobs
│   ├── tools/
│   │   └── task_tools.py          # 8 LangChain @tool functions
│   └── services/
│       └── task_service.py        # Business logic layer
├── frontend/
│   ├── src/
│   │   ├── App.jsx                # Main app with views + state
│   │   ├── api.js                 # API client
│   │   ├── utils.js               # Helpers + useToast
│   │   ├── index.css              # Dark glassmorphism design system
│   │   └── components/
│   │       ├── StatsPanel.jsx     # 6-metric stats bar
│   │       ├── TaskBoard.jsx      # 4-column Kanban board
│   │       ├── TaskCard.jsx       # Task card with overdue detection
│   │       ├── TaskModal.jsx      # Detail + edit + history view
│   │       ├── FilterBar.jsx      # Status/priority/assignee filters
│   │       ├── ChatWidget.jsx     # Floating AI chat widget
│   │       └── CreateTaskModal.jsx# Task creation form
├── ARCHITECTURE.md                # Full architecture design + evaluation
├── .env.example                   # Environment configuration template
├── requirements.txt               # Python dependencies
└── README.md
```

---

## 📊 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/webhook/google-chat` | ★ Google Chat webhook (primary) |
| `POST` | `/webhook/telegram` | Telegram webhook (secondary) |
| `POST` | `/agent` | AI agent natural language endpoint |
| `GET` | `/tasks` | List tasks with filters |
| `POST` | `/tasks` | Create task |
| `GET` | `/tasks/{id}` | Get task + history |
| `PUT` | `/tasks/{id}` | Update task fields |
| `PATCH` | `/tasks/{id}/complete` | Mark done |
| `DELETE` | `/tasks/{id}` | Delete task |
| `GET` | `/tasks/search?q=` | Full-text search |
| `GET` | `/tasks/overdue` | Overdue tasks |
| `GET` | `/tasks/focus` | Today's focus tasks |
| `GET` | `/tasks/stats` | Task statistics |
| `GET` | `/health` | Health + config check |

Full interactive docs: http://localhost:8000/docs

---

## 🎯 Evaluation Criteria Alignment

| Criterion | Implementation |
|-----------|---------------|
| Multi-Agent Architecture | LangGraph StateGraph with 6 specialized agents |
| Agent Orchestration | Explicit routing with conditional edges (Review only on CREATE) |
| Backend Engineering | FastAPI with proper DI, lifespan, error handling, 13 routes |
| FastAPI Implementation | Pydantic schemas, dependency injection, background tasks |
| LLM Integration | Gemini 2.0 Flash for planning + tool calling |
| Tool Usage & Reasoning | 8 LangChain tools with structured docstrings |
| System Design | Layered architecture: Route → Orchestrator → Agent → Tool → DB |
| Autonomous Features | Daily briefings, overdue alerts, weekly summaries via APScheduler |
| Code Quality | Clean separation: routes / agents / tools / services / models |
| Dashboard | Kanban board, real-time stats, search, AI chat widget |
