from langgraph.graph import StateGraph, END
from core.state import MeetMindState
from agents.extractor import run_extractor
from agents.owner_resolver import run_owner_resolver
from agents.task_creator import run_task_creator
from agents.comms_agent import run_comms_agent
from agents.monitor_escalator import run_monitor_escalator


def route_after_extraction(state: MeetMindState) -> str:
    """After extraction: retry if provider switched, else resolve owners."""
    if state["current_step"] == "retry_extraction":
        return "extractor"
    if state["workflow_status"] == "failed":
        return END
    return "owner_resolver"


def route_after_owner_resolution(state: MeetMindState) -> str:
    """After owner resolution: always go to task creator.
    Ambiguous items are skipped inside task_creator — workflow continues."""
    if state["workflow_status"] == "failed":
        return END
    return "task_creator"


def route_after_task_creation(state: MeetMindState) -> str:
    if state["workflow_status"] == "failed":
        return END
    return "comms_agent"


def route_after_comms(state: MeetMindState) -> str:
    if state["workflow_status"] == "failed":
        return END
    return "monitor_escalator"


def build_graph() -> StateGraph:
    """Build and compile the full MeetMind agent graph."""
    graph = StateGraph(MeetMindState)

    # ── Register all agent nodes ──────────────────────────
    graph.add_node("extractor",         run_extractor)
    graph.add_node("owner_resolver",    run_owner_resolver)
    graph.add_node("task_creator",      run_task_creator)
    graph.add_node("comms_agent",       run_comms_agent)
    graph.add_node("monitor_escalator", run_monitor_escalator)

    # ── Entry point ───────────────────────────────────────
    graph.set_entry_point("extractor")

    # ── Conditional edges (routing logic) ─────────────────
    graph.add_conditional_edges("extractor",         route_after_extraction)
    graph.add_conditional_edges("owner_resolver",    route_after_owner_resolution)
    graph.add_conditional_edges("task_creator",      route_after_task_creation)
    graph.add_conditional_edges("comms_agent",       route_after_comms)

    # ── Final edge ────────────────────────────────────────
    graph.add_edge("monitor_escalator", END)

    return graph.compile()


# Single compiled instance — import this everywhere
meetmind_graph = build_graph()