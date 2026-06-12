"""
Orchestrator – LangGraph StateGraph that coordinates all agents.
Manages the flow: Memory → Planner → Review (if creating) → Task Agent → Memory save

If Gemini API is unavailable (quota/auth error), automatically falls back
to the rule-based FallbackAgent so the system keeps working.
"""
from typing import TypedDict, Optional, Dict, Any, List
from langgraph.graph import StateGraph, END

from backend.agents import memory_agent, planner_agent, review_agent, task_agent
from backend.agents import fallback_agent


# ─────────────────────────────────────────────
#  State definition
# ─────────────────────────────────────────────

class AgentState(TypedDict):
    user_id: str
    user_message: str
    conversation_history: List
    intent: Optional[str]
    intent_confidence: float
    entities: Dict[str, Any]
    review_warnings: List[str]
    response: Optional[str]
    used_fallback: bool


# ─────────────────────────────────────────────
#  Node functions
# ─────────────────────────────────────────────

def memory_node(state: AgentState) -> AgentState:
    """Load conversation history for the user."""
    try:
        history = memory_agent.get_conversation_history(state["user_id"])
        context_str = memory_agent.format_history_for_prompt(state["user_id"])
        return {**state, "conversation_history": history, "_context_str": context_str}
    except Exception as e:
        print(f"[Orchestrator] Memory load error (non-fatal): {e}")
        return {**state, "conversation_history": [], "_context_str": ""}


def planner_node(state: AgentState) -> AgentState:
    """Parse user intent and entities using Gemini. Falls back to rule-based if Gemini fails."""
    try:
        context = state.get("_context_str", "")
        result = planner_agent.parse_intent(state["user_message"], context)

        # If Gemini returned UNKNOWN with 0 confidence, it likely failed — use fallback intent
        if result.intent == "UNKNOWN" and result.confidence == 0.0:
            fb_intent, fb_entities = fallback_agent.detect_intent(state["user_message"])
            return {
                **state,
                "intent": fb_intent,
                "intent_confidence": 0.7,
                "entities": fb_entities,
                "used_fallback": True,
            }

        return {
            **state,
            "intent": result.intent,
            "intent_confidence": result.confidence,
            "entities": result.entities,
            "used_fallback": False,
        }
    except Exception as e:
        print(f"[Orchestrator] Planner error, using fallback: {e}")
        # Gemini failed — use keyword-based intent detection
        fb_intent, fb_entities = fallback_agent.detect_intent(state["user_message"])
        return {
            **state,
            "intent": fb_intent,
            "intent_confidence": 0.7,
            "entities": fb_entities,
            "used_fallback": True,
        }


def review_node(state: AgentState) -> AgentState:
    """Validate task creation parameters."""
    entities = state.get("entities", {})
    title = entities.get("title", "")
    assigned_to = entities.get("assigned_to")
    priority = entities.get("priority")
    due_date = entities.get("due_date")

    if not title:
        return {**state, "review_warnings": []}

    try:
        is_valid, warnings, suggestions = review_agent.validate_task_creation(
            title=title,
            assigned_to=assigned_to,
            priority=priority,
            due_date=due_date,
        )
        updated_entities = {**entities}
        if not priority and suggestions.get("priority"):
            updated_entities["priority"] = suggestions["priority"]
        return {**state, "review_warnings": warnings, "entities": updated_entities}
    except Exception as e:
        print(f"[Orchestrator] Review error (non-fatal): {e}")
        return {**state, "review_warnings": []}


def task_agent_node(state: AgentState) -> AgentState:
    """Execute task operations. Uses Gemini agent if available, fallback agent otherwise."""
    warnings = state.get("review_warnings", [])

    # If planner already used fallback, skip Gemini task agent too
    if state.get("used_fallback"):
        response = fallback_agent.run_fallback_agent(
            user_message=state["user_message"],
            user_id=state["user_id"],
        )
    else:
        # Try Gemini task agent first
        try:
            intent_context = {
                "intent": state.get("intent"),
                "entities": state.get("entities", {}),
            }
            response = task_agent.run_task_agent(
                user_message=state["user_message"],
                user_id=state["user_id"],
                chat_history=state.get("conversation_history", []),
                intent_context=intent_context,
            )
            # If Gemini returned an error message, use fallback instead
            if "encountered an error" in response.lower() or "please try again" in response.lower():
                print("[Orchestrator] Gemini task agent returned error, switching to fallback")
                response = fallback_agent.run_fallback_agent(
                    user_message=state["user_message"],
                    user_id=state["user_id"],
                )
        except Exception as e:
            print(f"[Orchestrator] Task agent error, using fallback: {e}")
            response = fallback_agent.run_fallback_agent(
                user_message=state["user_message"],
                user_id=state["user_id"],
            )

    # Append review warnings if any
    if warnings:
        warning_text = "\n\n" + "\n".join(warnings)
        response = response + warning_text

    return {**state, "response": response}


def save_memory_node(state: AgentState) -> AgentState:
    """Save the conversation turn to memory."""
    try:
        if state.get("response"):
            memory_agent.save_turn(
                user_id=state["user_id"],
                human_message=state["user_message"],
                ai_response=state["response"],
            )
    except Exception as e:
        print(f"[Orchestrator] Memory save error (non-fatal): {e}")
    return state


# ─────────────────────────────────────────────
#  Routing logic
# ─────────────────────────────────────────────

def should_review(state: AgentState) -> str:
    """Route to review node only for task creation."""
    if state.get("intent") == "CREATE_TASK":
        return "review"
    return "task_agent"


# ─────────────────────────────────────────────
#  Build the graph
# ─────────────────────────────────────────────

def build_orchestrator() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("memory", memory_node)
    graph.add_node("planner", planner_node)
    graph.add_node("review", review_node)
    graph.add_node("task_agent", task_agent_node)
    graph.add_node("save_memory", save_memory_node)

    graph.set_entry_point("memory")
    graph.add_edge("memory", "planner")
    graph.add_conditional_edges("planner", should_review, {
        "review": "review",
        "task_agent": "task_agent",
    })
    graph.add_edge("review", "task_agent")
    graph.add_edge("task_agent", "save_memory")
    graph.add_edge("save_memory", END)

    return graph.compile()


# Singleton compiled orchestrator
_orchestrator = None


def get_orchestrator():
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = build_orchestrator()
    return _orchestrator


def process_message(user_message: str, user_id: str = "dashboard_user") -> Dict[str, Any]:
    """
    Main entry point – process a user message through the full agent pipeline.
    Returns dict with 'response' and 'intent'.
    """
    orchestrator = get_orchestrator()

    initial_state: AgentState = {
        "user_id": user_id,
        "user_message": user_message,
        "conversation_history": [],
        "intent": None,
        "intent_confidence": 0.0,
        "entities": {},
        "review_warnings": [],
        "response": None,
        "used_fallback": False,
    }

    final_state = orchestrator.invoke(initial_state)

    return {
        "response": final_state.get("response", "I couldn't process that request."),
        "intent": final_state.get("intent", "UNKNOWN"),
        "entities": final_state.get("entities", {}),
        "warnings": final_state.get("review_warnings", []),
    }
