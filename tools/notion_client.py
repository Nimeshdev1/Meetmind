import json
import os
from datetime import datetime


NOTION_FALLBACK_PATH = "./data/notion_fallback_tasks.json"


def create_notion_task(description: str, owner: str, deadline: str) -> dict:
    """
    Notion fallback — saves tasks to a local JSON file when JIRA fails.
    In a real system this would call the Notion API.
    For the demo this creates a visible fallback file judges can inspect.
    """
    # Load existing tasks
    tasks = []
    if os.path.exists(NOTION_FALLBACK_PATH):
        with open(NOTION_FALLBACK_PATH, "r") as f:
            tasks = json.load(f)

    task_id = f"NOTION-{len(tasks) + 1:03d}"
    new_task = {
        "id":          task_id,
        "description": description,
        "owner":       owner,
        "deadline":    deadline,
        "created_at":  datetime.now().isoformat(),
        "source":      "JIRA fallback"
    }
    tasks.append(new_task)

    with open(NOTION_FALLBACK_PATH, "w") as f:
        json.dump(tasks, f, indent=2)

    print(f"      [NOTION FALLBACK] Saved task {task_id}: {description[:40]}...")
    return {"success": True, "notion_page_id": task_id}