"""
Multi-agent orchestrator built with LangGraph.

This is the heart of the "multi-agent workflow" requirement: a small
state graph with a router node that classifies the user's intent and then
dispatches to exactly one specialist agent node. Each agent node is a thin
adapter around the corresponding agent class in backend/agents/*.py.

Why a rule-based router instead of an LLM call?
------------------------------------------------
Routing only needs to choose among 8 well-separated intents (coding vs.
debugging vs. quiz vs. document Q&A vs. tool use vs. multi-step planning
vs. general chat vs. general research), which keyword heuristics handle reliably, instantly, for free, and -- critically --
identically whether or not an LLM API key is configured. This keeps the
whole orchestrator usable offline. The graph still gives genuine value:
it formalizes the multi-agent workflow as explicit nodes/edges/state
(rather than an if/else chain buried in a route handler), and would be
trivial to swap the `classify_intent` node below for an LLM-based
classifier if higher routing accuracy were needed later.
"""
import re
from typing import TypedDict, Optional

from langgraph.graph import StateGraph, END

from backend.agents.research_agent import research_agent
from backend.agents.rag_agent import rag_agent
from backend.agents.coding_agent import coding_agent
from backend.agents.debug_agent import debug_agent
from backend.agents.tool_agent import tool_agent
from backend.agents.planner_agent import planner_agent
from backend.agents.general_agent import general_agent


class AgentState(TypedDict, total=False):
    message: str
    requested_agent: str          # "auto" or an explicit agent name
    agent_used: str
    collection_names: list[str]   # for research agent (search across docs)
    collection_name: Optional[str]  # for rag agent (single document)
    language: str
    response: str
    sources: list[str]
    extra: dict


_CODE_KEYWORDS = re.compile(
    r"\b(write|generate|create|implement)\b.*\b(code|function|class|script|program|algorithm)\b"
    r"|\b(python|java|javascript|typescript|c\+\+|cpp|golang|rust|sql)\b.*\b(function|program|script|code)\b",
    re.IGNORECASE,
)
_DEBUG_KEYWORDS = re.compile(
    r"\b(debug|bug|error|exception|traceback|fix this|not working|stack trace|optimi[sz]e this code)\b",
    re.IGNORECASE,
)
_TOOL_KEYWORDS = re.compile(
    r"\b(calculate|compute|what is \d|what's \d)\b"
    r"|^[\s\d\.\+\-\*/\(\)%]+$"
    r"|\b(search the web|look up|google|current price|latest news|today's|right now|"
    r"current weather|what's the latest)\b",
    re.IGNORECASE,
)
_PLANNING_KEYWORDS = re.compile(
    r"\b(compare|step by step|break (this|it) down|first.*then|and then)\b"
    r"|\?.*\?"          # two or more question marks -> multiple distinct questions
    r"|\b\w+,\s*\w+,\s*(and\s+)?\w+\b.*\?",  # "X, Y, and Z?" -- enumerated multi-part ask
    re.IGNORECASE,
)
_DOCUMENT_KEYWORDS = re.compile(
    r"\b(document|documents|file|files|upload(ed)?|pdf|attachment|attached|"
    r"according to (the|my)|in the (text|document|file|pdf)|"
    r"summarize (this|the|my)|based on (the|my) (document|file|upload))\b",
    re.IGNORECASE,
)


def classify_intent(state: AgentState) -> AgentState:
    """Router node: decide which specialist agent should handle this message."""
    requested = state.get("requested_agent", "auto")
    if requested and requested != "auto":
        state["agent_used"] = requested
        return state

    text = state["message"]

    if _DEBUG_KEYWORDS.search(text):
        state["agent_used"] = "debug"
    elif _CODE_KEYWORDS.search(text) or text.strip().lower().startswith(("write a", "generate a", "create a function")):
        state["agent_used"] = "coding"
    elif _TOOL_KEYWORDS.search(text):
        state["agent_used"] = "tool"
    elif state.get("collection_name"):
        # A specific document is in context -> treat as RAG Q&A on that document
        state["agent_used"] = "rag"
    elif state.get("collection_names") and _PLANNING_KEYWORDS.search(text):
        # Multi-part request over the document set -> decompose + plan
        state["agent_used"] = "planner"
    elif state.get("collection_names") and _DOCUMENT_KEYWORDS.search(text):
        # The user has documents uploaded AND is explicitly referring to them
        # ("according to the document", "summarize this file", ...) -> search docs.
        state["agent_used"] = "research"
    else:
        # No document context, or a plain general-knowledge / conversational
        # question -> answer directly from the LLM, the same way ChatGPT's
        # default mode does. This is the fallback that used to incorrectly
        # be "research" (which only has anything useful to say when the
        # user has uploaded documents).
        state["agent_used"] = "general"

    return state


def route_after_classify(state: AgentState) -> str:
    return state["agent_used"]


def run_general(state: AgentState) -> AgentState:
    result = general_agent.run(query=state["message"])
    state["response"] = result["response"]
    state["sources"] = result.get("sources", [])
    return state


def run_research(state: AgentState) -> AgentState:
    result = research_agent.run(query=state["message"], collection_names=state.get("collection_names", []))
    state["response"] = result["response"]
    state["sources"] = result.get("sources", [])
    return state


def run_rag(state: AgentState) -> AgentState:
    collection_name = state.get("collection_name")
    if not collection_name:
        state["response"] = "Please select a document to chat with the RAG agent."
        state["sources"] = []
        return state
    result = rag_agent.run(query=state["message"], collection_name=collection_name)
    state["response"] = result["response"]
    state["sources"] = result.get("sources", [])
    return state


def run_coding(state: AgentState) -> AgentState:
    result = coding_agent.run(prompt=state["message"], language=state.get("language", "python"))
    state["response"] = result["response"]
    state["sources"] = []
    state["extra"] = {"code": result["code"], "explanation": result["explanation"], "language": result["language"]}
    return state


def run_debug(state: AgentState) -> AgentState:
    result = debug_agent.run(code=state["message"], language=state.get("language", "python"))
    state["response"] = result["response"]
    state["sources"] = []
    state["extra"] = {
        "issues_found": result["issues_found"],
        "fixed_code": result["fixed_code"],
        "optimization_notes": result["optimization_notes"],
    }
    return state


def run_tool(state: AgentState) -> AgentState:
    result = tool_agent.run(query=state["message"])
    state["response"] = result["response"]
    state["sources"] = result.get("sources", [])
    state["extra"] = result.get("extra", {})
    return state


def run_planner(state: AgentState) -> AgentState:
    result = planner_agent.run(query=state["message"], collection_names=state.get("collection_names", []))
    state["response"] = result["response"]
    state["sources"] = result.get("sources", [])
    state["extra"] = result.get("extra", {})
    return state


def _build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("classify", classify_intent)
    graph.add_node("general", run_general)
    graph.add_node("research", run_research)
    graph.add_node("rag", run_rag)
    graph.add_node("coding", run_coding)
    graph.add_node("debug", run_debug)
    graph.add_node("tool", run_tool)
    graph.add_node("planner", run_planner)

    graph.set_entry_point("classify")
    graph.add_conditional_edges(
        "classify",
        route_after_classify,
        {"general": "general", "research": "research", "rag": "rag", "coding": "coding",
         "debug": "debug", "tool": "tool", "planner": "planner"},
    )
    graph.add_edge("general", END)
    graph.add_edge("research", END)
    graph.add_edge("rag", END)
    graph.add_edge("coding", END)
    graph.add_edge("debug", END)
    graph.add_edge("tool", END)
    graph.add_edge("planner", END)
    return graph.compile()


_compiled_graph = _build_graph()


def run_orchestrator(
    message: str,
    requested_agent: str = "auto",
    collection_names: list[str] | None = None,
    collection_name: str | None = None,
    language: str = "python",
) -> AgentState:
    """Public entry point used by the /api/chat route."""
    initial_state: AgentState = {
        "message": message,
        "requested_agent": requested_agent,
        "collection_names": collection_names or [],
        "collection_name": collection_name,
        "language": language,
    }
    final_state = _compiled_graph.invoke(initial_state)
    return final_state
