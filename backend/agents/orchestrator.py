"""
Orchestrator – LangGraph StateGraph that coordinates all agents.
Manages the flow: Memory → Planner → Review (if creating) → Task Agent → Memory save
"""
from typing import TypedDict, Optional, Dict, Any, List
from langgraph.graph import StateGraph, END

from backend.agents import memory_agent, planner_agent, review_agent, task_agent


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


# ─────────────────────────────────────────────
#  Node functions
# ─────────────────────────────────────────────

def memory_node(state: AgentState) -> AgentState:
    """Load conversation history for the user."""
    history = memory_agent.get_conversation_history(state["user_id"])
    context_str = memory_agent.format_history_for_prompt(state["user_id"])
    return {**state, "conversation_history": history, "_context_str": context_str}


def planner_node(state: AgentState) -> AgentState:
    """Parse user intent and entities using Gemini."""
    context = state.get("_context_str", "")
    result = planner_agent.parse_intent(state["user_message"], context)
    return {
        **state,
        "intent": result.intent,
        "intent_confidence": result.confidence,
        "entities": result.entities,
    }


def review_node(state: AgentState) -> AgentState:
    """Validate task creation parameters."""
    entities = state.get("entities", {})
    title = entities.get("title", "")
    assigned_to = entities.get("assigned_to")
    priority = entities.get("priority")
    due_date = entities.get("due_date")

    if not title:
        # No title to validate yet, skip
        return {**state, "review_warnings": []}

    is_valid, warnings, suggestions = review_agent.validate_task_creation(
        title=title,
        assigned_to=assigned_to,
        priority=priority,
        due_date=due_date,
    )

    # Apply suggestions back to entities
    updated_entities = {**entities}
    if not priority and suggestions.get("priority"):
        updated_entities["priority"] = suggestions["priority"]

    return {**state, "review_warnings": warnings, "entities": updated_entities}


def task_agent_node(state: AgentState) -> AgentState:
    """Execute task operations using the Task Management Agent."""
    # Build context-enriched message for the agent
    warnings = state.get("review_warnings", [])
    enriched_message = state["user_message"]

    # Pass intent context to help the agent
    intent_context = {
        "intent": state.get("intent"),
        "entities": state.get("entities", {}),
    }

    response = task_agent.run_task_agent(
        user_message=enriched_message,
        user_id=state["user_id"],
        chat_history=state.get("conversation_history", []),
        intent_context=intent_context,
    )

    # Append review warnings to response if any
    if warnings:
        warning_text = "\n\n" + "\n".join(warnings)
        response = response + warning_text

    return {**state, "response": response}


def save_memory_node(state: AgentState) -> AgentState:
    """Save the conversation turn to memory."""
    if state.get("response"):
        memory_agent.save_turn(
            user_id=state["user_id"],
            human_message=state["user_message"],
            ai_response=state["response"],
        )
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

    # Add nodes
    graph.add_node("memory", memory_node)
    graph.add_node("planner", planner_node)
    graph.add_node("review", review_node)
    graph.add_node("task_agent", task_agent_node)
    graph.add_node("save_memory", save_memory_node)

    # Set entry point
    graph.set_entry_point("memory")

    # Add edges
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
    }

    final_state = orchestrator.invoke(initial_state)

    return {
        "response": final_state.get("response", "I couldn't process that request."),
        "intent": final_state.get("intent", "UNKNOWN"),
        "entities": final_state.get("entities", {}),
        "warnings": final_state.get("review_warnings", []),
    }
