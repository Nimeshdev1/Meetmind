import json
import re
from core.llm_router import get_large_llm
from core.state import MeetMindState, log
from tools.audit_logger import persist_log

TEAM_ROSTER_PATH = "./data/team_roster.json"

RESOLVER_PROMPT = """You are matching task owners from a meeting to a company team roster.

TEAM ROSTER:
{roster}

TASKS TO RESOLVE:
{tasks}

For each task, match the owner_hint to the closest team member.
Return ONLY a valid JSON array, nothing else:
[
  {{
    "id": "task_001",
    "resolved_owner": "Full name from roster or empty string",
    "owner_email": "email from roster or empty string",
    "confidence": 0.95,
    "ambiguous": false,
    "ambiguity_reason": ""
  }}
]

Rules:
- If owner_hint is empty string → set ambiguous: true, reason: "No owner mentioned in meeting"
- If owner_hint matches a name clearly → confidence > 0.8, ambiguous: false
- If owner_hint could be 2+ people → set ambiguous: true, reason: explain who it could be
- If hint like "someone" / "whoever" / "the team" → ambiguous: true
- NEVER guess. If genuinely unclear, mark ambiguous.
- confidence is your match certainty (0.0 to 1.0)"""


def load_roster() -> list:
    with open(TEAM_ROSTER_PATH, "r") as f:
        return json.load(f)["members"]


def run_owner_resolver(state: MeetMindState) -> MeetMindState:
    """
    Owner Resolver Agent — Step 3 of the workflow.
    Maps owner hints to real team members.
    Flags ambiguities — NEVER guesses.
    """
    print("\n👤 [Owner Resolver] Resolving owners...")

    roster = load_roster()
    llm = get_large_llm(state["llm_provider"])

    # Only resolve items that are still in 'extracted' status
    items_to_resolve = [i for i in state["action_items"] if i["status"] == "extracted"]

    tasks_json = json.dumps([
        {"id": i["id"], "description": i["description"], "owner_hint": i["owner_hint"]}
        for i in items_to_resolve
    ], indent=2)

    roster_json = json.dumps(roster, indent=2)

    prompt = RESOLVER_PROMPT.format(roster=roster_json, tasks=tasks_json)

    try:
        response = llm.invoke(prompt)
        raw = response.content.strip()
        raw = re.sub(r"^```(?:json)?", "", raw).strip()
        raw = re.sub(r"```$", "", raw).strip()

        resolutions = json.loads(raw)

        # Map resolutions back to action items
        resolution_map = {r["id"]: r for r in resolutions}
        updated_items = []
        ambiguities = list(state["ambiguities"])

        resolved_count = 0
        ambiguous_count = 0

        for item in state["action_items"]:
            res = resolution_map.get(item["id"])
            if not res:
                updated_items.append(item)
                continue

            if res.get("ambiguous", False):
                # Flag it — do NOT guess
                updated_item = {
                    **item,
                    "status": "owner_ambiguous",
                    "confidence": res.get("confidence", 0.0),
                }
                ambiguities.append({
                    "task_id":     item["id"],
                    "description": item["description"],
                    "owner_hint":  item["owner_hint"],
                    "reason":      res.get("ambiguity_reason", "Unclear owner"),
                })
                ambiguous_count += 1
                print(f"   ⚠️  AMBIGUOUS: {item['description'][:50]}... → {res.get('ambiguity_reason')}")
            else:
                updated_item = {
                    **item,
                    "resolved_owner": res.get("resolved_owner", ""),
                    "owner_email":    res.get("owner_email", ""),
                    "confidence":     res.get("confidence", 0.0),
                    "status":         "owner_resolved",
                }
                resolved_count += 1
                print(f"   ✅ Resolved: {item['description'][:45]}... → {res.get('resolved_owner')}")

            updated_items.append(updated_item)

        new_status = "awaiting_human_input" if ambiguities else "creating_tasks"

        new_log = log(
            state, "OwnerResolver", "resolution_complete",
            f"Resolved: {resolved_count}, Ambiguous: {ambiguous_count}",
            "success" if ambiguous_count == 0 else "warning"
        )

        persist_log(new_log[-1:])  # Save latest entry to SQLite

        print(f"\n   📊 Summary: {resolved_count} resolved, {ambiguous_count} flagged ambiguous")
        if ambiguities:
            print(f"   ⏸️  Workflow pausing — human input needed for {ambiguous_count} task(s)")

        return {
            **state,
            "action_items":   updated_items,
            "ambiguities":    ambiguities,
            "current_step":   "owner_resolution_done",
            "workflow_status": new_status,
            "audit_log":      new_log,
        }

    except Exception as e:
        print(f"   ❌ Owner Resolver error: {e}")
        new_log = log(state, "OwnerResolver", "resolution_failed", str(e), "failure")
        return {
            **state,
            "errors": state["errors"] + [str(e)],
            "workflow_status": "failed",
            "audit_log": new_log,
        }