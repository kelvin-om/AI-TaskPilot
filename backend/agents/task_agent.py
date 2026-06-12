"""
Task Management Agent – the core executor agent.
Uses Gemini LLM with LangChain tool calling to handle task operations.
Receives structured intent from the Planner Agent and executes appropriate tools.
"""
from typing import Optional, Dict, Any

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from backend.config import get_settings
from backend.tools.task_tools import ALL_TOOLS

settings = get_settings()

# NOTE: Uses TODAY and USER_ID as plain text placeholders — replaced at runtime.
# This avoids Python .format() conflicts with curly braces in the prompt text.
TASK_AGENT_SYSTEM_PROMPT = """You are TaskPilot AI, an intelligent task management assistant.
You help teams organize their work through natural conversation.

You have access to tools to:
- Create tasks
- List and filter tasks
- Update tasks (reassign, reprioritize, reschedule)
- Complete/close tasks
- Search tasks
- Get overdue tasks
- Get focus recommendations
- Get statistics

Guidelines:
1. Always be helpful, concise, and friendly.
2. When creating tasks, confirm the details clearly.
3. When listing tasks, format them in a readable way.
4. If you need to find a task by name but don't have an ID, use search_tasks first.
5. For date references like "Friday" or "tomorrow", calculate the actual date (today is TODAY).
6. Always use the appropriate tool rather than making up data.
7. If the user's request is ambiguous, make a reasonable assumption and proceed.
8. After completing an action, provide a clear confirmation message.
9. Use emojis sparingly to make responses friendly but professional.

The user's ID is: USER_ID
"""


def build_agent_executor(today: str, user_id: str) -> AgentExecutor:
    """Build a LangChain agent executor with Gemini and all task tools."""
    # Replace placeholders in the system prompt
    system_prompt = TASK_AGENT_SYSTEM_PROMPT.replace("TODAY", today).replace("USER_ID", user_id)

    llm = ChatGoogleGenerativeAI(
        model="gemini-2.0-flash",
        google_api_key=settings.gemini_api_key,
        temperature=0.3,
        max_retries=0,
    )

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder("chat_history", optional=True),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ])

    llm_with_tools = llm.bind_tools(ALL_TOOLS)
    agent = create_tool_calling_agent(llm_with_tools, ALL_TOOLS, prompt)
    return AgentExecutor(agent=agent, tools=ALL_TOOLS, verbose=True, max_iterations=5)


def run_task_agent(
    user_message: str,
    user_id: str = "system",
    chat_history: list = None,
    intent_context: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Execute the Task Management Agent with the given user message.
    Returns the agent's natural language response.
    """
    from datetime import date
    today = date.today().isoformat()

    # Build context-enriched message if we have intent info
    enriched_message = user_message
    if intent_context and intent_context.get("entities"):
        entities = intent_context["entities"]
        hints = []
        if entities.get("task_id"):
            hints.append(f"[Note: User is referring to task ID #{entities['task_id']}]")
        if hints:
            enriched_message = f"{user_message}\n{' '.join(hints)}"

    executor = build_agent_executor(today=today, user_id=user_id)

    history_messages = []
    if chat_history:
        for role, content in chat_history[-4:]:  # last 4 messages for context
            if role == "human":
                history_messages.append(HumanMessage(content=content))
            else:
                history_messages.append(AIMessage(content=content))

    try:
        result = executor.invoke({
            "input": enriched_message,
            "chat_history": history_messages,
        })
        return result.get("output", "I couldn't process that request. Please try again.")
    except Exception as e:
        print(f"[TaskAgent] Error: {e}")
        return "I encountered an error processing your request. Please try again or rephrase your query."
