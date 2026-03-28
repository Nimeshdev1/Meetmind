from core.state import MeetMindState, log
from tools.jira_client import create_jira_task_with_retry
from tools.notion_client import create_notion_task
from tools.audit_logger import persist_log


def run_task_creator(state: MeetMindState) -> MeetMindState:
    """
    Task Creator Agent — Step 4 of the workflow.
    Creates JIRA tasks for all resolved items.
    Retries up to 3x on failure, then falls back to Notion.
    Ambiguous items are skipped (waiting for human input).
    """
    print("\n🔧 [Task Creator] Creating tasks...")

    updated_items = list(state["action_items"])
    task_ids_created = list(state["task_ids_created"])
    audit_entries = list(state["audit_log"])
    jira_failure_count = state["jira_failure_count"]
    errors = list(state["errors"])

    for i, item in enumerate(updated_items):
        # Only process resolved items
        if item["status"] != "owner_resolved":
            print(f"   ⏭️  Skipping {item['id']} (status: {item['status']})")
            continue

        owner = item.get("resolved_owner", "")
        email = item.get("owner_email", "")
        deadline = item.get("deadline", "")
        description = item["description"]

        print(f"   📋 Creating task: {description[:50]}... → {owner}")

        # Try JIRA first
        jira_result = create_jira_task_with_retry(description, email, deadline)

        if jira_result["success"]:
            updated_items[i] = {
                **item,
                "status":         "task_created",
                "jira_ticket_id": jira_result["ticket_id"],
            }
            task_ids_created.append(jira_result["ticket_id"])

            entry = log(
                {"audit_log": audit_entries},
                "TaskCreator", "jira_task_created",
                f"Created {jira_result['ticket_id']} for '{description[:40]}' → {owner}",
                "success"
            )
            audit_entries = entry

        else:
            # JIRA failed all retries — use Notion fallback
            jira_failure_count += 1
            print(f"   🔄 JIRA failed for task {item['id']} — using Notion fallback")

            notion_result = create_notion_task(description, owner, deadline)

            if notion_result["success"]:
                updated_items[i] = {
                    **item,
                    "status":          "task_created",
                    "notion_page_id":  notion_result["notion_page_id"],
                }
                task_ids_created.append(notion_result["notion_page_id"])

                entry = log(
                    {"audit_log": audit_entries},
                    "TaskCreator", "notion_fallback_used",
                    f"JIRA failed. Created {notion_result['notion_page_id']} in Notion for '{description[:40]}'",
                    "warning"
                )
                audit_entries = entry
            else:
                updated_items[i] = {**item, "status": "task_failed"}
                errors.append(f"Both JIRA and Notion failed for task {item['id']}")

                entry = log(
                    {"audit_log": audit_entries},
                    "TaskCreator", "task_creation_failed",
                    f"All systems failed for task {item['id']}: {description[:40]}",
                    "failure"
                )
                audit_entries = entry

    created_count = sum(1 for i in updated_items if i["status"] == "task_created")
    failed_count  = sum(1 for i in updated_items if i["status"] == "task_failed")

    print(f"\n   📊 Summary: {created_count} created, {failed_count} failed, {jira_failure_count} JIRA failures")

    persist_log(audit_entries[-created_count - failed_count:])  # persist new entries

    return {
        **state,
        "action_items":      updated_items,
        "task_ids_created":  task_ids_created,
        "jira_failure_count": jira_failure_count,
        "errors":            errors,
        "current_step":      "tasks_created",
        "workflow_status":   "sending_comms",
        "audit_log":         audit_entries,
    }