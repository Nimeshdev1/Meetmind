import warnings
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)
import os
from dotenv import load_dotenv

load_dotenv()

# ── LLM ─────────────────────────────────────────────────────
GROQ_API_KEY        = os.getenv("GROQ_API_KEY", "")
GOOGLE_API_KEY      = os.getenv("GOOGLE_API_KEY", "")

GROQ_LARGE_MODEL    = "llama-3.3-70b-versatile"
GROQ_SMALL_MODEL    = "llama-3.1-8b-instant"
GEMINI_MODEL        = "gemini-2.0-flash"

# ── JIRA ─────────────────────────────────────────────────────
JIRA_BASE_URL       = os.getenv("JIRA_BASE_URL", "")
JIRA_EMAIL          = os.getenv("JIRA_EMAIL", "")
JIRA_API_TOKEN      = os.getenv("JIRA_API_TOKEN", "")
JIRA_PROJECT_KEY    = os.getenv("JIRA_PROJECT_KEY", "MEET")

# ── App ──────────────────────────────────────────────────────
AUDIT_DB_PATH       = os.getenv("AUDIT_DB_PATH", "./data/audit.db")
MOCK_COMMS          = os.getenv("MOCK_COMMS", "true").lower() == "true"
MOCK_JIRA           = os.getenv("MOCK_JIRA",  "true").lower() == "true"
LOG_LEVEL           = os.getenv("LOG_LEVEL", "INFO")

# ── Retry settings ───────────────────────────────────────────
MAX_JIRA_RETRIES    = 3
RETRY_BACKOFF       = [1, 3, 9]

# ── Monitor polling intervals (short for demo) ───────────────
POLL_INTERVALS      = [10, 20, 30]