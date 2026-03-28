import time
from datetime import datetime
from core.llm_router import get_large_llm
from core.state import MeetMindState, log
from tools.audit_logger import persist_log
from core.config import POLL_INTERVALS
import json


ESCALATION_PROMPT = """You are an escalation manager AI. A task has stalled and missed its deadline.

Task Details:
- Description: {description}
- Original Owner: {owner}
- Deadline: {deadline}
- Days Overdue: {days_overdue}
- JIRA Ticket: {ticket_id}

Manager to escalate to: {manager}

Write a concise, professional escalation message to the manager.
- State the task clearly
- Mention it is overdue by {days_overdue} day(s)
- Ask them to follow up with {owner} or reassign
- Keep it under 100 words
- Plain text only"""


def get_manager(owner_name: str) -> str:
    """Look up manager from team roster."""
    try:
        with open("./data/team_roster.json", "r") as f:
            roster = json.load(f)["members"]
        for member in roster:
            if member["name"].lower() == owner_name.lower():
                return member.get("manager", "Sneha")
        return "Sneha"
    except Exception:
        return "Sneha"


def simulate_task_poll(ticket_id: str, poll_number: int, stall_ticket: str) -> str:
    """
    stall_ticket is pending at poll 1, stalled at poll 2+.
    Everything else completes at poll 1.
    """
    if ticket_id == stall_ticket:
        if poll_number == 1:
            return "pending"
        else:
            return "stalled"
    return "completed"


def run_monitor_escalator(state: MeetMindState) -> MeetMindState:
    """
    Monitor & Escalator Agent — Step 6 of the workflow.
    Polls task completion at defined intervals.
    Detects stalls and escalates with context — never silently ignores.
    Escalates each stalled task only once.
    """
    print("\n🚨 [Monitor & Escalator] Starting task monitoring...")
    print(f"   Monitoring {len(state['task_ids_created'])} created tasks")
    print(f"   Poll schedule: {POLL_INTERVALS} seconds (demo mode)\n")

    updated_items = list(state["action_items"])
    escalations   = list(state["escalations"])
    audit_entries = list(state["audit_log"])
    errors        = list(state["errors"])
    llm           = get_large_llm(state["llm_provider"])

    # Only monitor tasks that were successfully created
    tasks_to_monitor = [
        i for i in updated_items if i["status"] == "task_created"
    ]

    # Pick the last created task to stall — guaranteed escalation for demo
    stall_ticket = ""
    if tasks_to_monitor:
        stall_ticket = (
            tasks_to_monitor[-1].get("jira_ticket_id") or
            tasks_to_monitor[-1].get("notion_page_id") or ""
        )
        print(f"   🎯 Demo stall target: {stall_ticket} "
              f"({tasks_to_monitor[-1]['description'][:40]}...)")

    for poll_num, wait_seconds in enumerate(POLL_INTERVALS, start=1):
        print(f"\n   ⏱️  Poll {poll_num}/{len(POLL_INTERVALS)} "
              f"— waiting {wait_seconds}s...")
        time.sleep(wait_seconds)

        still_open = []

        for item in tasks_to_monitor:
            ticket_id   = item.get("jira_ticket_id") or item.get("notion_page_id", "")
            poll_status = simulate_task_poll(ticket_id, poll_num, stall_ticket)

            if poll_status == "completed":
                for i, t in enumerate(updated_items):
                    if t["id"] == item["id"]:
                        updated_items[i] = {**t, "status": "completed"}
                        break
                print(f"   ✅ {ticket_id} — COMPLETED: "
                      f"{item['description'][:45]}...")
                entry = log(
                    {"audit_log": audit_entries}, "Monitor",
                    "task_completed",
                    f"{ticket_id} completed by "
                    f"{item.get('resolved_owner', 'Unknown')}",
                    "success"
                )
                audit_entries = entry

            elif poll_status == "pending":
                still_open.append(item)
                print(f"   ⏳ {ticket_id} — IN PROGRESS: "
                      f"{item['description'][:45]}...")

            else:
                # stalled — escalate only once per task
                already_escalated = any(
                    e["task_id"] == item["id"] for e in escalations
                )

                if not already_escalated:
                    days_overdue = poll_num
                    owner        = item.get("resolved_owner", "Unknown")
                    manager      = get_manager(owner)
                    deadline     = item.get("deadline", "Not set")

                    print(f"\n   🔴 STALL DETECTED: "
                          f"{item['description'][:50]}...")
                    print(f"      Owner: {owner} | "
                          f"Overdue by: {days_overdue} day(s)")
                    print(f"      Escalating to manager: {manager}")

                    prompt = ESCALATION_PROMPT.format(
                        description  = item["description"],
                        owner        = owner,
                        deadline     = deadline,
                        days_overdue = days_overdue,
                        ticket_id    = ticket_id,
                        manager      = manager,
                    )

                    try:
                        response    = llm.invoke(prompt)
                        esc_message = response.content.strip()
                    except Exception:
                        esc_message = (
                            f"Hi {manager}, task "
                            f"'{item['description'][:40]}' assigned to "
                            f"{owner} is overdue by {days_overdue} day(s). "
                            f"Please follow up. Ticket: {ticket_id}"
                        )

                    print(f"\n      📨 Escalation message:")
                    print(f"      " + "-" * 45)
                    for line in esc_message.split("\n"):
                        print(f"      {line}")
                    print(f"      " + "-" * 45)

                    escalation_record = {
                        "task_id":        item["id"],
                        "description":    item["description"],
                        "original_owner": owner,
                        "escalated_to":   manager,
                        "reason":         f"Task stalled — overdue by "
                                          f"{days_overdue} day(s)",
                        "timestamp":      datetime.now().isoformat(),
                    }
                    escalations.append(escalation_record)

                    for i, t in enumerate(updated_items):
                        if t["id"] == item["id"]:
                            updated_items[i] = {**t, "status": "escalated"}
                            break

                    entry = log(
                        {"audit_log": audit_entries}, "Monitor",
                        "task_escalated",
                        f"{ticket_id} escalated to {manager} — "
                        f"overdue {days_overdue}d. Owner: {owner}",
                        "warning"
                    )
                    audit_entries = entry

                # Keep in still_open regardless — poll continues
                still_open.append(item)

        tasks_to_monitor = still_open
        if not tasks_to_monitor:
            print(f"\n   🎉 All tasks resolved by poll {poll_num}!")
            break

    completed_count = sum(1 for i in updated_items if i["status"] == "completed")
    escalated_count = sum(1 for i in updated_items if i["status"] == "escalated")
    ambiguous_count = sum(1 for i in updated_items if i["status"] == "owner_ambiguous")

    print(f"\n   📊 Final Monitor Summary:")
    print(f"      ✅ Completed  : {completed_count}")
    print(f"      🔴 Escalated  : {escalated_count}")
    print(f"      ⚠️  Ambiguous  : {ambiguous_count} (awaiting human input)")

    final_log = log(
        {"audit_log": audit_entries}, "Monitor",
        "monitoring_complete",
        f"Completed: {completed_count}, Escalated: {escalated_count}, "
        f"Ambiguous: {ambiguous_count}",
        "success"
    )
    persist_log(final_log[-1:])

    return {
        **state,
        "action_items":    updated_items,
        "escalations":     escalations,
        "current_step":    "monitoring_done",
        "workflow_status": "completed",
        "audit_log":       final_log,
        "errors":          errors,
    }