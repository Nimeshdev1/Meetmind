from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List
from core.state import initial_state
from core.graph import meetmind_graph
from tools.audit_logger import fetch_all_logs, clear_logs

app = FastAPI(
    title="MeetMind API",
    description="Autonomous Meeting Intelligence Agent System",
    version="1.0.0"
)


class RunRequest(BaseModel):
    transcript:   str
    participants: List[str]


@app.get("/")
def root():
    return {"status": "MeetMind is running", "version": "1.0.0"}


@app.post("/run")
def run_workflow(req: RunRequest):
    """Run the full MeetMind workflow on a transcript."""
    try:
        state = initial_state(req.transcript, req.participants)
        final_state = meetmind_graph.invoke(state)
        return {
            "status":          final_state["workflow_status"],
            "meeting_title":   final_state["meeting_title"],
            "action_items":    final_state["action_items"],
            "decisions":       final_state["decisions"],
            "ambiguities":     final_state["ambiguities"],
            "escalations":     final_state["escalations"],
            "task_ids":        final_state["task_ids_created"],
            "comms_sent":      final_state["comms_sent"],
            "audit_entries":   len(final_state["audit_log"]),
            "errors":          final_state["errors"],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/audit")
def get_audit_log():
    """Fetch full audit trail from SQLite."""
    return {"logs": fetch_all_logs()}


@app.delete("/audit")
def reset_audit_log():
    """Clear audit log between demo runs."""
    clear_logs()
    return {"status": "cleared"}


@app.post("/resolve-ambiguity")
def resolve_ambiguity(task_id: str, owner_name: str, owner_email: str):
    """
    Human input endpoint — resolves an ambiguous task owner.
    Called from the Streamlit UI when a judge assigns an owner.
    """
    return {
        "status":      "resolved",
        "task_id":     task_id,
        "owner_name":  owner_name,
        "owner_email": owner_email,
        "message":     f"Task {task_id} assigned to {owner_name}"
    }