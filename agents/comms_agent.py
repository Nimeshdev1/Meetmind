import json
from core.llm_router import get_small_llm
from core.state import MeetMindState, log
from tools.smtp_mock import send_bulk_emails
from tools.audit_logger import persist_log

SUMMARY_PROMPT = """You are writing a professional meeting summary email.

Meeting Title: {meeting_title}
Date: {meeting_date}
Participants: {participants}

Decisions Made:
{decisions}

Action Items Created:
{action_items}

Ambiguous Items (need owner assignment):
{ambiguities}

Write a clear, professional meeting summary email body.
- Start with a brief 1-sentence meeting recap
- List all decisions made
- List all action items with owner and deadline (or TBD)
- If there are ambiguous items, note them as needing owner assignment
- End with a professional closing line
Keep it concise and scannable. Use plain text only, no markdown."""


def run_comms_agent(state: MeetMindState) -> MeetMindState:
    """
    Comms Agent — Step 5 of the workflow.
    Drafts a structured meeting summary and sends to all participants.
    """
    print("\n📧 [Comms Agent] Drafting and sending summary...")

    llm = get_small_llm(state["llm_provider"])

    # Build action items summary for prompt
    resolved_items = [i for i in state["action_items"] if i["status"] == "task_created"]
    action_items_text = "\n".join([
        f"- {i['description']} | Owner: {i.get('resolved_owner','TBD')} | "
        f"Deadline: {i.get('deadline','TBD')} | "
        f"Ticket: {i.get('jira_ticket_id') or i.get('notion_page_id','N/A')}"
        for i in resolved_items
    ]) or "None"

    ambiguities_text = "\n".join([
        f"- {a['description']} | Reason: {a['reason']}"
        for a in state["ambiguities"]
    ]) or "None"

    decisions_text = "\n".join(
        [f"- {d}" for d in state["decisions"]]
    ) or "None"

    prompt = SUMMARY_PROMPT.format(
        meeting_title=state["meeting_title"],
        meeting_date=state["meeting_date"],
        participants=", ".join(state["participants"]),
        decisions=decisions_text,
        action_items=action_items_text,
        ambiguities=ambiguities_text,
    )

    try:
        response = llm.invoke(prompt)
        summary_text = response.content.strip()

        print(f"\n   📝 Summary drafted ({len(summary_text)} chars)")
        print("   " + "-" * 50)
        for line in summary_text.split("\n")[:8]:    # preview first 8 lines
            print(f"   {line}")
        print("   ...")
        print("   " + "-" * 50)

        # Send to all participants
        subject = f"Meeting Summary: {state['meeting_title']} — {state['meeting_date']}"
        delivery = send_bulk_emails(state["participants"], subject, summary_text)

        print(f"\n   📬 Delivered to {len(delivery['delivered'])}/{delivery['total']} participants")
        if delivery["failed"]:
            print(f"   ⚠️  Failed: {delivery['failed']}")

        new_log = log(
            state, "CommsAgent", "summary_sent",
            f"Summary sent to {len(delivery['delivered'])}/{delivery['total']} participants. "
            f"Subject: {subject}",
            "success" if not delivery["failed"] else "warning"
        )
        persist_log(new_log[-1:])

        return {
            **state,
            "comms_sent":     True,
            "summary_text":   summary_text,
            "current_step":   "comms_done",
            "workflow_status": "monitoring",
            "audit_log":      new_log,
        }

    except Exception as e:
        print(f"   ❌ Comms Agent error: {e}")
        new_log = log(state, "CommsAgent", "comms_failed", str(e), "failure")
        return {
            **state,
            "errors": state["errors"] + [str(e)],
            "comms_sent": False,
            "workflow_status": "failed",
            "audit_log": new_log,
        }