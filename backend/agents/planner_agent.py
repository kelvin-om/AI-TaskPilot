"""
Planner Agent – uses Gemini LLM to parse user intent and extract entities.
Classifies natural language into structured AgentIntent objects.
"""
import json
from dataclasses import dataclass, field
from typing import Optional, Dict, Any

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage

from backend.config import get_settings

settings = get_settings()

INTENT_TYPES = [
    "CREATE_TASK",
    "UPDATE_TASK",
    "LIST_TASKS",
    "COMPLETE_TASK",
    "SEARCH_TASKS",
    "GET_OVERDUE",
    "GET_FOCUS",
    "GET_STATS",
    "GET_RECOMMENDATIONS",
    "UNKNOWN",
]

# NOTE: Uses TODAY_DATE as a plain text placeholder replaced at runtime via str.replace()
# This avoids conflicts with Python's .format() and the JSON curly braces in the schema
PLANNER_SYSTEM_PROMPT = """You are an AI task management assistant's intent parser.
Your job is to analyze user messages and extract their intent and relevant entities.

Respond ONLY with valid JSON matching this exact structure:
{
  "intent": "<one of the INTENT_TYPES>",
  "confidence": <0.0 to 1.0>,
  "entities": {
    "title": "<task title if mentioned>",
    "assigned_to": "<person name if mentioned>",
    "priority": "<low|medium|high|urgent if mentioned>",
    "due_date": "<YYYY-MM-DD format if date mentioned>",
    "task_id": <integer if a task ID is mentioned, else null>,
    "status": "<todo|in_progress|done|cancelled if mentioned>",
    "search_query": "<search terms if searching>",
    "description": "<additional task details if mentioned>"
  }
}

INTENT_TYPES:
- CREATE_TASK: user wants to create, add, assign a new task
- UPDATE_TASK: user wants to modify, change, reassign, reschedule a task
- LIST_TASKS: user wants to see, show, or list tasks (with optional filters)
- COMPLETE_TASK: user wants to mark a task done/finished/completed
- SEARCH_TASKS: user wants to find a specific task by keyword
- GET_OVERDUE: user asks about overdue, late, or missed deadlines
- GET_FOCUS: user asks what to work on, focus today, priority tasks
- GET_STATS: user asks for summary, overview, statistics
- GET_RECOMMENDATIONS: user asks for recommendations or suggestions
- UNKNOWN: cannot determine intent

Rules:
- Extract "assigned_to" only if a person's name is clearly mentioned
- For due_date, convert relative dates like "tomorrow", "Friday", "next week" to YYYY-MM-DD
- Today's date is TODAY_DATE
- If priority is not mentioned, omit it from entities
- Only include entities that are clearly present in the message
- Do NOT include markdown, backticks, or explanation text — JSON ONLY
"""


@dataclass
class AgentIntent:
    intent: str
    confidence: float
    entities: Dict[str, Any] = field(default_factory=dict)


def parse_intent(user_message: str, conversation_context: str = "") -> AgentIntent:
    # Fast fallback if API key is missing or invalid format (Gemini keys start with AIzaSy)
    if not settings.gemini_api_key or not settings.gemini_api_key.strip().startswith("AIzaSy"):
        print("[PlannerAgent] Invalid/missing Gemini API key. Skipping LLM call.")
        return AgentIntent(intent="UNKNOWN", confidence=0.0, entities={})

    from datetime import date
    today = date.today().isoformat()

    # str.replace avoids .format() conflicts with the JSON braces in the prompt
    system_prompt = PLANNER_SYSTEM_PROMPT.replace("TODAY_DATE", today)

    if conversation_context:
        full_message = f"{conversation_context}\n\nCurrent user message: {user_message}"
    else:
        full_message = user_message

    try:
        llm = ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",
            google_api_key=settings.gemini_api_key,
            temperature=0.1,
            max_retries=0,
        )
        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=full_message),
        ])

        raw = response.content.strip()
        # Strip markdown code blocks if Gemini wraps response in ```json ... ```
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        data = json.loads(raw)
        return AgentIntent(
            intent=data.get("intent", "UNKNOWN"),
            confidence=float(data.get("confidence", 0.5)),
            entities={
                k: v for k, v in data.get("entities", {}).items()
                if v is not None and v != "" and v != "null"
            },
        )

    except Exception as e:
        print(f"[PlannerAgent] Error parsing intent: {e}")
        return AgentIntent(intent="UNKNOWN", confidence=0.0, entities={})