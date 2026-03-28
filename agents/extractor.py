import json
import re
from core.llm_router import get_large_llm
from core.state import MeetMindState, log


EXTRACTION_PROMPT = """You are an expert meeting analyst. Analyze the meeting transcript below and extract:
1. All action items (tasks that someone needs to do)
2. All decisions made in the meeting
3. The meeting title and participants

Return ONLY a valid JSON object in this exact format, nothing else:
{{
  "meeting_title": "string",
  "participants": ["name1", "name2"],
  "decisions": ["decision 1", "decision 2"],
  "action_items": [
    {{
      "id": "task_001",
      "description": "Clear description of what needs to be done",
      "owner_hint": "Name mentioned or empty string if unclear",
      "deadline": "YYYY-MM-DD or empty string if not mentioned",
      "confidence": 0.9
    }}
  ]
}}

Rules:
- confidence is how confident you are about the owner (0.0 to 1.0). If no owner mentioned, set 0.0
- If deadline not mentioned, use empty string
- If owner not mentioned or unclear, use empty string for owner_hint
- Extract EVERY action item, even vague ones
- id format must be task_001, task_002, task_003 etc.

TRANSCRIPT:
{transcript}"""


def run_extractor(state: MeetMindState) -> MeetMindState:
    """
    Extractor Agent — Step 2 of the workflow.
    Parses raw transcript into structured action items.
    """
    print("\n🔍 [Extractor Agent] Starting extraction...")

    llm = get_large_llm(state["llm_provider"])

    prompt = EXTRACTION_PROMPT.format(transcript=state["transcript"])

    try:
        response = llm.invoke(prompt)
        raw = response.content.strip()

        # Strip markdown code fences if LLM wrapped it
        raw = re.sub(r"^```(?:json)?", "", raw).strip()
        raw = re.sub(r"```$", "", raw).strip()

        data = json.loads(raw)

        # Build action items matching our state schema
        action_items = []
        for item in data.get("action_items", []):
            action_items.append({
                "id":               item.get("id", f"task_{len(action_items)+1:03d}"),
                "description":      item.get("description", ""),
                "owner_hint":       item.get("owner_hint", ""),
                "resolved_owner":   None,
                "owner_email":      None,
                "deadline":         item.get("deadline", ""),
                "confidence":       float(item.get("confidence", 0.0)),
                "status":           "extracted",
                "jira_ticket_id":   None,
                "notion_page_id":   None,
            })

        new_log = log(
            state, "Extractor", "extraction_complete",
            f"Extracted {len(action_items)} action items, {len(data.get('decisions', []))} decisions",
            "success"
        )

        print(f"   ✅ Extracted {len(action_items)} action items")
        for item in action_items:
            print(f"      • {item['description'][:60]}... | owner_hint: '{item['owner_hint']}'")

        return {
            **state,
            "meeting_title":  data.get("meeting_title", "Untitled Meeting"),
            "participants":   data.get("participants", state["participants"]),
            "decisions":      data.get("decisions", []),
            "action_items":   action_items,
            "current_step":   "extraction_done",
            "workflow_status": "resolving_owners",
            "audit_log":      new_log,
        }

    except json.JSONDecodeError as e:
        print(f"   ❌ JSON parse error: {e}")
        new_log = log(state, "Extractor", "extraction_failed", f"JSON error: {e}", "failure")
        return {
            **state,
            "errors": state["errors"] + [f"Extractor JSON error: {e}"],
            "workflow_status": "failed",
            "audit_log": new_log,
        }

    except Exception as e:
        print(f"   ❌ Extractor error: {e}")
        # Auto-switch to Gemini fallback if Groq fails
        if state["llm_provider"] == "groq":
            print("   🔄 Switching to Gemini fallback...")
            new_log = log(state, "Extractor", "provider_switch", "Groq failed, switching to Gemini", "warning")
            return {
                **state,
                "llm_provider": "gemini",
                "current_step": "retry_extraction",
                "audit_log": new_log,
            }
        new_log = log(state, "Extractor", "extraction_failed", str(e), "failure")
        return {
            **state,
            "errors": state["errors"] + [str(e)],
            "workflow_status": "failed",
            "audit_log": new_log,
        }