from typing import TypedDict, List, Optional, Literal
from datetime import datetime


class ActionItem(TypedDict):
    id: str
    description: str
    owner_hint: str
    resolved_owner: Optional[str]
    owner_email: Optional[str]
    deadline: Optional[str]
    confidence: float
    status: Literal[
        "extracted", "owner_resolved", "owner_ambiguous",
        "task_created", "task_failed", "completed", "escalated"
    ]
    jira_ticket_id: Optional[str]
    notion_page_id: Optional[str]


class AuditEntry(TypedDict):
    timestamp: str
    agent: str
    action: str
    detail: str
    status: Literal["success", "failure", "warning", "info"]


class AmbiguityFlag(TypedDict):
    task_id: str
    description: str
    owner_hint: str
    reason: str


class EscalationRecord(TypedDict):
    task_id: str
    description: str
    original_owner: str
    escalated_to: str
    reason: str
    timestamp: str


class MeetMindState(TypedDict):
    transcript: str
    participants: List[str]
    action_items: List[ActionItem]
    decisions: List[str]
    meeting_title: str
    meeting_date: str
    current_step: str
    workflow_status: Literal[
        "initializing", "extracting", "resolving_owners",
        "awaiting_human_input", "creating_tasks",
        "sending_comms", "monitoring", "completed", "failed"
    ]
    ambiguities: List[AmbiguityFlag]
    errors: List[str]
    jira_failure_count: int
    llm_provider: Literal["groq", "gemini"]
    task_ids_created: List[str]
    comms_sent: bool
    summary_text: str
    escalations: List[EscalationRecord]
    audit_log: List[AuditEntry]


def initial_state(transcript: str, participants: List[str]) -> MeetMindState:
    return MeetMindState(
        transcript=transcript,
        participants=participants,
        action_items=[], decisions=[],
        meeting_title="", meeting_date=datetime.now().strftime("%Y-%m-%d"),
        current_step="init", workflow_status="initializing",
        ambiguities=[], errors=[], jira_failure_count=0,
        llm_provider="groq", task_ids_created=[],
        comms_sent=False, summary_text="",
        escalations=[], audit_log=[],
    )


def log(state, agent, action, detail, status="info"):
    entry = {
        "timestamp": datetime.now().isoformat(),
        "agent": agent, "action": action,
        "detail": detail, "status": status,
    }
    return state["audit_log"] + [entry]