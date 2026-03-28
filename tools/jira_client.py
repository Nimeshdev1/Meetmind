import requests
import json
import time
from core.config import (
    JIRA_BASE_URL, JIRA_EMAIL, JIRA_API_TOKEN,
    JIRA_PROJECT_KEY, MOCK_JIRA, MAX_JIRA_RETRIES, RETRY_BACKOFF
)


def create_jira_task(description: str, owner_email: str, deadline: str) -> dict:
    """
    Create a task in JIRA.
    Returns {"success": True, "ticket_id": "MEET-123"} or {"success": False, "error": "..."}
    """
    if MOCK_JIRA:
        # Simulate JIRA response — realistic fake ticket ID
        import random
        ticket_id = f"MEET-{random.randint(100, 999)}"
        print(f"      [MOCK JIRA] Created ticket {ticket_id}: {description[:40]}...")
        return {"success": True, "ticket_id": ticket_id}

    # Real JIRA API call
    url = f"{JIRA_BASE_URL}/rest/api/3/issue"
    auth = (JIRA_EMAIL, JIRA_API_TOKEN)
    headers = {"Content-Type": "application/json"}

    payload = {
        "fields": {
            "project":     {"key": JIRA_PROJECT_KEY},
            "summary":     description,
            "description": {
                "type":    "doc",
                "version": 1,
                "content": [{"type": "paragraph", "content": [{"type": "text", "text": description}]}]
            },
            "issuetype":   {"name": "Task"},
            "assignee":    {"emailAddress": owner_email} if owner_email else None,
            "duedate":     deadline if deadline else None,
        }
    }

    response = requests.post(url, auth=auth, headers=headers, json=payload, timeout=10)

    if response.status_code == 201:
        ticket_id = response.json().get("key", "UNKNOWN")
        return {"success": True, "ticket_id": ticket_id}
    else:
        return {"success": False, "error": f"HTTP {response.status_code}: {response.text}"}


def create_jira_task_with_retry(description: str, owner_email: str, deadline: str) -> dict:
    """
    Wrapper with retry logic — 3 attempts with exponential backoff.
    This is the function agents call — never call create_jira_task directly.
    """
    for attempt in range(MAX_JIRA_RETRIES):
        result = create_jira_task(description, owner_email, deadline)
        if result["success"]:
            return result

        wait = RETRY_BACKOFF[attempt] if attempt < len(RETRY_BACKOFF) else 9
        print(f"      ⚠️  JIRA attempt {attempt + 1} failed: {result['error']}")
        if attempt < MAX_JIRA_RETRIES - 1:
            print(f"      ⏳ Retrying in {wait}s...")
            time.sleep(wait)

    return {"success": False, "error": "All JIRA retries exhausted"}