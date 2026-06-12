# AI-TaskPilot – Architecture Design Document

## Architecture Diagram

![AI-TaskPilot Architecture](docs/architecture.png)

---

## System Architecture (Mermaid)

```mermaid
flowchart TD
    subgraph COMM["Communication Layer"]
        GC["🟢 Google Chat Bot\nPrimary · HTTP Webhook\nPOST /webhook/google-chat"]
        TG["✈️ Telegram Bot\nSecondary · Webhook\nPOST /webhook/telegram"]
    end

    subgraph API["FastAPI Backend (Python)"]
        ROUTES["REST API · 12 Endpoints\nCORS · Lifespan · Background Tasks"]
    end

    subgraph PIPELINE["LangGraph Orchestrator · StateGraph"]
        MEM1["💾 Memory Agent\nLoad History"]
        PLAN["🧠 Planner Agent\nGemini 2.0 Flash\nIntent + Entity Extraction"]
        REV["✅ Review Agent\nDuplicate Detection\nValidation · Priority Suggestion"]
        TASK["⚙️ Task Agent\nLangChain Tool Calling\n8 Tools via Gemini"]
        MEM2["💾 Memory Agent\nSave Turn"]
    end

    subgraph TOOLS["LangChain Tools (8)"]
        T1["create_task"]
        T2["list_tasks"]
        T3["update_task"]
        T4["complete_task"]
        T5["search_tasks"]
        T6["get_overdue_tasks"]
        T7["get_focus_tasks"]
        T8["get_task_stats"]
    end

    subgraph SCHED["Scheduler Agent · APScheduler"]
        S1["🌅 Daily 9AM Briefing"]
        S2["⏰ Every 2h Overdue Alert"]
        S3["📊 Friday 5PM Summary"]
    end

    subgraph DB["SQLite Database"]
        TB1["tasks"]
        TB2["task_history"]
        TB3["conversations"]
        TB4["telegram_users"]
    end

    FE["🖥️ React + Vite Dashboard\nKanban · Stats · Search · AI Chat"]

    GC -->|HTTP POST| API
    TG -->|HTTP POST| API
    FE <-->|REST API| API
    API --> PIPELINE
    MEM1 --> PLAN
    PLAN -->|"intent=CREATE"| REV
    PLAN -->|"other intents"| TASK
    REV --> TASK
    TASK --> TOOLS
    TASK --> MEM2
    TOOLS --> DB
    MEM1 --> DB
    MEM2 --> DB
    SCHED -->|"broadcast"| GC
    SCHED -->|"broadcast"| TG
    SCHED --> DB
```

---

## Architecture Design Rationale

### Why This Architecture?

The core design principle is **separation of concerns with explicit routing**. Each agent has a single responsibility, and the LangGraph StateGraph makes the flow auditable and testable — critical for a production task management system.

### Agent Interaction & Workflow

```
User Message (Google Chat / Telegram / Dashboard)
         │
         ▼
    FastAPI Route
         │
         ▼
    [1] Memory Agent ──── Loads last 6 conversation turns from SQLite
         │                Provides context to avoid "who is 'he'?" ambiguity
         ▼
    [2] Planner Agent ─── Gemini 2.0 Flash with structured JSON output
         │                Extracts: intent + entities (title, assignee, 
         │                due_date, priority, task_id, search_query)
         │
         ├── intent == CREATE_TASK?
         │        │
         │        ▼
         │   [3] Review Agent ── Duplicate check (word overlap similarity)
         │                       Missing field warnings
         │                       Auto-suggest priority from keywords
         │
         └── all intents ──────►
                         │
                         ▼
                  [4] Task Agent ── Gemini LLM with bound tools
                         │         Selects appropriate tool(s) from 8 available
                         │         Generates natural language response
                         │
                         ▼
                  [5] Memory Agent ── Saves (human_msg, ai_response) pair
                         │
                         ▼
                      Response → User
```

### Communication Flow

**Google Chat (Primary):**
```
User → Google Chat Space
     → Google Chat sends POST to https://your-domain/webhook/google-chat
     → FastAPI handles synchronously (returns JSON in HTTP response body)
     → Google Chat renders the response in the conversation
```

**Telegram (Secondary):**
```
User → Telegram Bot
     → Telegram sends POST to https://your-domain/webhook/telegram
     → FastAPI adds to BackgroundTasks (async processing)
     → Bot API call to send response back
```

**Proactive Scheduler Messages:**
```
APScheduler Job fires (9AM daily / every 2h / Friday 5PM)
     → Calls Google Chat REST API with service account token
     → Sends to configured GOOGLE_CHAT_SPACE_ID
     → Also sends to all registered Telegram users
```

### Data Flow

```
User Input
  → FastAPI receives raw text
  → Orchestrator extracts intent (Gemini LLM)
  → Tool called with structured parameters
  → SQLite query executed via SQLAlchemy ORM
  → Tool returns formatted string
  → Task Agent formats final response (Gemini LLM)
  → Conversation saved to SQLite
  → Response returned to user
```

### Scalability Considerations

| Concern | Current (Dev) | Production Path |
|---------|--------------|-----------------|
| **Database** | SQLite | PostgreSQL via `DATABASE_URL` swap |
| **Agent State** | In-memory per request | Redis-backed LangGraph checkpointing |
| **Scheduler** | APScheduler (in-process) | Celery + Redis for distributed workers |
| **Auth** | None (single user) | JWT + per-user Google Chat ID isolation |
| **LLM Costs** | Gemini Flash (low cost) | Add response caching with Redis |
| **Horizontal Scale** | Single uvicorn | Gunicorn with multiple workers |

---

## HiDevs Architecture Copilot Evaluation

*(Based on the tool at https://app.hidevs.xyz/dave → Architecture Copilot)*

### What I Liked
- The copilot's suggestion to use **LangGraph** for the agent orchestration layer was spot-on. It correctly identified that a simple prompt→response loop would not be sufficient for multi-agent coordination.
- The recommendation to separate the **Planner** (intent understanding) from the **Executor** (task operations) is a sound architectural principle — it mirrors how human teams work (PM vs engineer).
- The suggestion to use **APScheduler** for the autonomous assistance jobs was practical and production-ready.

### What I Changed
1. **Added a Review Agent** as an explicit pipeline step — the copilot didn't include validation as a separate agent, but duplicate detection and priority suggestion deserve their own component.
2. **Made Memory persistent (SQLite-backed)** — the copilot suggested in-memory history, which breaks across server restarts. SQLite ensures conversation context survives restarts.
3. **Split communication layers clearly** — Google Chat as primary (synchronous HTTP bot) vs Telegram as secondary (async webhook), rather than treating them as equivalent.
4. **Added TaskHistory audit table** — the copilot didn't include change tracking, which is essential for a production task management system.

### What Could Be Improved
1. **RAG for task search** — Instead of simple ILIKE queries, embedding-based semantic search (using Gemini Embeddings + pgvector) would dramatically improve the "find the deployment task" experience.
2. **Event-driven architecture** — For true scalability, replacing direct service calls with an event bus (Kafka / Pub/Sub) between agents would decouple them and allow independent scaling.
3. **Multi-workspace support** — The current architecture is single-workspace; adding workspace/org isolation would make it enterprise-ready.
4. **LLM fallback chain** — If Gemini is unavailable, the system fails. A fallback to a simpler rules-based intent parser (like the original skeleton) would improve resilience.
5. **Observability** — The copilot didn't mention it, but adding LangSmith tracing for agent calls and Prometheus metrics for API health would be essential for production.
