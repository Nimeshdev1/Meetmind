import streamlit as st
import time
import json
import os
import sys
import threading

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.state import initial_state
from core.graph import meetmind_graph
from tools.audit_logger import fetch_all_logs, clear_logs

# ── Page config ───────────────────────────────────────────────────
st.set_page_config(
    page_title="MeetMind",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Sora:wght@300;400;600;700&display=swap');

html, body, [class*="css"] { font-family: 'Sora', sans-serif; }
.main { background-color: #0D1117; }
.stApp {
    background: linear-gradient(135deg, #0D1117 0%, #0D1B2A 100%);
    color: #E6EDF3;
}
.meetmind-header {
    background: linear-gradient(90deg, #1E3A5F 0%, #2563EB 50%, #1E3A5F 100%);
    border-radius: 12px; padding: 28px 36px; margin-bottom: 24px;
    border: 1px solid #2563EB44; box-shadow: 0 4px 32px #2563EB22;
}
.meetmind-header h1 {
    font-family: 'JetBrains Mono', monospace; font-size: 2.4rem;
    font-weight: 600; color: #FFFFFF; margin: 0 0 4px 0; letter-spacing: -1px;
}
.meetmind-header p { color: #93C5FD; font-size: 1rem; margin: 0; font-weight: 300; }
.agent-card {
    background: #161B22; border: 1px solid #30363D; border-radius: 10px;
    padding: 14px 18px; margin: 6px 0;
    font-family: 'JetBrains Mono', monospace; font-size: 0.85rem;
}
.agent-card.running { border-color: #F59E0B; background: #1C1A0F; box-shadow: 0 0 12px #F59E0B33; }
.agent-card.done    { border-color: #22C55E; background: #0F1C12; box-shadow: 0 0 12px #22C55E22; }
.metric-card {
    background: #161B22; border: 1px solid #30363D;
    border-radius: 10px; padding: 16px 20px; text-align: center;
}
.metric-card .value { font-family: 'JetBrains Mono', monospace; font-size: 2rem; font-weight: 600; color: #2563EB; }
.metric-card .label { font-size: 0.8rem; color: #8B949E; margin-top: 4px; }
.badge { display: inline-block; padding: 2px 10px; border-radius: 20px; font-size: 0.75rem; font-weight: 600; font-family: 'JetBrains Mono', monospace; }
.badge-green  { background: #0F2E1A; color: #22C55E; border: 1px solid #22C55E44; }
.badge-red    { background: #2E0F0F; color: #EF4444; border: 1px solid #EF444444; }
.badge-yellow { background: #2E1F0F; color: #F59E0B; border: 1px solid #F59E0B44; }
.badge-blue   { background: #0F1C2E; color: #60A5FA; border: 1px solid #60A5FA44; }
.audit-row { font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; padding: 6px 12px; border-radius: 6px; margin: 3px 0; border-left: 3px solid transparent; }
.audit-success { border-left-color: #22C55E; background: #0F1C12; color: #86EFAC; }
.audit-warning { border-left-color: #F59E0B; background: #1C1A0F; color: #FCD34D; }
.audit-failure { border-left-color: #EF4444; background: #1C0F0F; color: #FCA5A5; }
.audit-info    { border-left-color: #60A5FA; background: #0F1C2E; color: #93C5FD; }
.log-container { max-height: 320px; overflow-y: auto; background: #0D1117; border: 1px solid #30363D; border-radius: 10px; padding: 12px; }
.ambiguity-box { background: #1C1A0F; border: 1px solid #F59E0B66; border-radius: 10px; padding: 16px 20px; margin: 8px 0; }
.ambiguity-box h4 { color: #F59E0B; font-family: 'JetBrains Mono', monospace; font-size: 0.85rem; margin: 0 0 6px 0; }
.ambiguity-box p  { color: #D4A72C; font-size: 0.82rem; margin: 0; }
.section-title { font-family: 'JetBrains Mono', monospace; font-size: 0.7rem; color: #8B949E; text-transform: uppercase; letter-spacing: 2px; margin-bottom: 10px; padding-bottom: 6px; border-bottom: 1px solid #21262D; }
.resolved-badge { background: #0F2E1A; border: 1px solid #22C55E44; border-radius: 8px; padding: 8px 14px; font-size: 0.82rem; color: #22C55E; font-family: 'JetBrains Mono', monospace; margin: 4px 0; }
[data-testid="stSidebar"] { background: #0D1117; border-right: 1px solid #21262D; }
</style>
""", unsafe_allow_html=True)


# ── Session state init ────────────────────────────────────────────
# This is the KEY fix — results survive button clicks
if "final_state"        not in st.session_state: st.session_state.final_state        = None
if "pipeline_ran"       not in st.session_state: st.session_state.pipeline_ran       = False
if "resolved_owners"    not in st.session_state: st.session_state.resolved_owners    = {}
if "last_scenario"      not in st.session_state: st.session_state.last_scenario      = None


# ── Helpers ───────────────────────────────────────────────────────
def load_transcript(path):
    with open(path, "r") as f:
        return f.read()

def status_badge(status):
    badges = {
        "completed":       '<span class="badge badge-green">✓ completed</span>',
        "task_created":    '<span class="badge badge-green">✓ created</span>',
        "owner_resolved":  '<span class="badge badge-blue">→ resolved</span>',
        "owner_ambiguous": '<span class="badge badge-yellow">⚠ ambiguous</span>',
        "escalated":       '<span class="badge badge-red">↑ escalated</span>',
        "task_failed":     '<span class="badge badge-red">✗ failed</span>',
    }
    return badges.get(status, f'<span class="badge badge-blue">{status}</span>')

def render_audit_logs():
    logs = fetch_all_logs()
    if not logs:
        st.markdown('<p style="color:#8B949E;font-size:0.8rem">No logs yet.</p>', unsafe_allow_html=True)
        return
    html = '<div class="log-container">'
    for entry in reversed(logs):
        css = {"success":"audit-success","warning":"audit-warning","failure":"audit-failure","info":"audit-info"}.get(entry["status"],"audit-info")
        ts  = entry["timestamp"][11:19]
        html += (f'<div class="audit-row {css}"><span style="opacity:0.6">{ts}</span> '
                 f'<strong>[{entry["agent"]}]</strong> {entry["action"]} — {entry["detail"][:65]}</div>')
    html += '</div>'
    st.markdown(html, unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<p class="section-title">⚙ Configuration</p>', unsafe_allow_html=True)

    scenario = st.selectbox(
        "Demo Scenario",
        ["scenario_1_meeting_to_action", "scenario_2_sla_breach",
         "scenario_3_ambiguous_owner", "Custom Input"],
    )

    participants_input = st.text_input(
        "Participants (comma separated emails)",
        value="ansh@company.com, priya@company.com, rohan@company.com, meera@company.com"
    )

    st.divider()
    st.markdown('<p class="section-title">⚡ Quick Actions</p>', unsafe_allow_html=True)

    if st.button("🗑️ Clear & Reset", use_container_width=True):
        clear_logs()
        for f in ["./data/sent_emails.json", "./data/notion_fallback_tasks.json"]:
            if os.path.exists(f): os.remove(f)
        # Clear session state too
        st.session_state.final_state     = None
        st.session_state.pipeline_ran    = False
        st.session_state.resolved_owners = {}
        st.session_state.last_scenario   = None
        st.success("Reset complete!")
        st.rerun()

    st.divider()
    st.markdown("""
    <div style="font-size:0.75rem;color:#8B949E;line-height:1.8">
    <strong style="color:#60A5FA">MeetMind</strong><br>
    ET AI Hackathon 2026<br>PS2: Agentic Workflows<br><br>
    <strong style="color:#60A5FA">Stack</strong><br>
    LangGraph · Groq · FastAPI<br>Llama 3.3 70B · Gemini Flash
    </div>""", unsafe_allow_html=True)


# ── Header ────────────────────────────────────────────────────────
st.markdown("""
<div class="meetmind-header">
    <h1>🧠 MeetMind</h1>
    <p>Autonomous Meeting Intelligence · ET AI Hackathon 2026 · PS2: Agentic Workflows</p>
</div>""", unsafe_allow_html=True)


# ── Transcript ────────────────────────────────────────────────────
st.markdown('<p class="section-title">📄 Meeting Transcript</p>', unsafe_allow_html=True)

transcript_text = ""
if scenario == "Custom Input":
    transcript_text = st.text_area("Paste your meeting transcript here", height=200)
else:
    path = f"./data/sample_transcripts/{scenario}.txt"
    if os.path.exists(path):
        transcript_text = load_transcript(path)
        st.text_area("Loaded transcript (read-only)", value=transcript_text, height=160, disabled=True)
    else:
        st.error(f"File not found: {path}")

# Reset results if scenario changed
if scenario != st.session_state.last_scenario and st.session_state.pipeline_ran:
    st.session_state.final_state     = None
    st.session_state.pipeline_ran    = False
    st.session_state.resolved_owners = {}
    st.session_state.last_scenario   = scenario

col_run, _ = st.columns([1, 3])
with col_run:
    run_clicked = st.button("▶  Run MeetMind", type="primary",
                            use_container_width=True,
                            disabled=not transcript_text.strip())

st.divider()


# ── Run pipeline ──────────────────────────────────────────────────
if run_clicked and transcript_text.strip():
    st.session_state.last_scenario   = scenario
    st.session_state.resolved_owners = {}
    participants = [p.strip() for p in participants_input.split(",") if p.strip()]

    st.markdown('<p class="section-title">🤖 Agent Pipeline — Live Execution</p>', unsafe_allow_html=True)

    agents_meta = [
        ("🔍", "Extractor",      "Parsing transcript → structured action items"),
        ("👤", "Owner Resolver", "Mapping owners → team roster, flagging ambiguities"),
        ("🔧", "Task Creator",   "Creating JIRA tasks with retry + Notion fallback"),
        ("📧", "Comms Agent",    "Drafting & sending meeting summary"),
        ("🚨", "Monitor",        "Polling task completion, escalating stalls"),
    ]

    placeholders = []
    for icon, name, desc in agents_meta:
        ph = st.empty()
        ph.markdown(
            f'<div class="agent-card">{icon} <strong>{name}</strong>'
            f'<span style="color:#8B949E;margin-left:12px;font-size:0.8rem">{desc}</span>'
            f'<span style="float:right;color:#8B949E">⏳ waiting</span></div>',
            unsafe_allow_html=True)
        placeholders.append((ph, icon, name, desc))

    result_box = {}

    def run_graph():
        s = initial_state(transcript_text, participants)
        result_box["final"] = meetmind_graph.invoke(s)

    t = threading.Thread(target=run_graph)
    t.start()

    cur = 0
    with st.spinner(""):
        while t.is_alive():
            for idx, (ph, icon, name, desc) in enumerate(placeholders):
                if idx < cur:
                    ph.markdown(f'<div class="agent-card done">{icon} <strong>{name}</strong><span style="color:#8B949E;margin-left:12px;font-size:0.8rem">{desc}</span><span style="float:right;color:#22C55E">✓ done</span></div>', unsafe_allow_html=True)
                elif idx == cur:
                    ph.markdown(f'<div class="agent-card running">{icon} <strong>{name}</strong><span style="color:#8B949E;margin-left:12px;font-size:0.8rem">{desc}</span><span style="float:right;color:#F59E0B">⚡ running...</span></div>', unsafe_allow_html=True)
            time.sleep(2)
            cur = min(cur + 1, len(placeholders) - 1)

    t.join()
    for ph, icon, name, desc in placeholders:
        ph.markdown(f'<div class="agent-card done">{icon} <strong>{name}</strong><span style="color:#8B949E;margin-left:12px;font-size:0.8rem">{desc}</span><span style="float:right;color:#22C55E">✓ done</span></div>', unsafe_allow_html=True)

    # ✅ Save to session state — survives all future button clicks
    st.session_state.final_state  = result_box.get("final")
    st.session_state.pipeline_ran = True


# ── Display results (reads from session_state, NOT from run) ──────
if st.session_state.pipeline_ran and st.session_state.final_state:
    final = st.session_state.final_state

    st.markdown('<p class="section-title">📊 Results</p>', unsafe_allow_html=True)

    m1, m2, m3, m4, m5 = st.columns(5)
    with m1: st.markdown(f'<div class="metric-card"><div class="value">{len(final["task_ids_created"])}</div><div class="label">Tasks Created</div></div>', unsafe_allow_html=True)
    with m2: st.markdown(f'<div class="metric-card"><div class="value">{len(final["decisions"])}</div><div class="label">Decisions</div></div>', unsafe_allow_html=True)
    with m3: st.markdown(f'<div class="metric-card"><div class="value" style="color:#F59E0B">{len(final["ambiguities"])}</div><div class="label">Ambiguities</div></div>', unsafe_allow_html=True)
    with m4: st.markdown(f'<div class="metric-card"><div class="value" style="color:#EF4444">{len(final["escalations"])}</div><div class="label">Escalations</div></div>', unsafe_allow_html=True)
    with m5: st.markdown(f'<div class="metric-card"><div class="value" style="color:#22C55E">{"✓" if final["comms_sent"] else "✗"}</div><div class="label">Comms Sent</div></div>', unsafe_allow_html=True)

    st.divider()
    left_col, right_col = st.columns([3, 2])

    with left_col:
        st.markdown('<p class="section-title">📋 Action Items</p>', unsafe_allow_html=True)
        for item in final["action_items"]:
            badge_html = status_badge(item["status"])
            ticket   = item.get("jira_ticket_id") or item.get("notion_page_id") or "—"
            owner    = item.get("resolved_owner") or item.get("owner_hint") or "Unassigned"
            deadline = item.get("deadline") or "TBD"
            st.markdown(
                f'<div class="agent-card" style="margin:4px 0">'
                f'<div style="display:flex;justify-content:space-between;align-items:center">'
                f'<span style="font-family:Sora;font-size:0.85rem;color:#E6EDF3">'
                f'{item["description"][:65]}{"..." if len(item["description"])>65 else ""}'
                f'</span>{badge_html}</div>'
                f'<div style="margin-top:6px;font-size:0.75rem;color:#8B949E">'
                f'👤 {owner} &nbsp;|&nbsp; 📅 {deadline} &nbsp;|&nbsp; 🎫 {ticket}'
                f'</div></div>',
                unsafe_allow_html=True)

        if final["decisions"]:
            st.divider()
            st.markdown('<p class="section-title">✅ Decisions Made</p>', unsafe_allow_html=True)
            for d in final["decisions"]:
                st.markdown(
                    f'<div class="agent-card" style="border-color:#22C55E44">'
                    f'<span style="color:#22C55E;margin-right:8px">✓</span>'
                    f'<span style="font-size:0.85rem;font-family:Sora">{d}</span></div>',
                    unsafe_allow_html=True)

        if final["escalations"]:
            st.divider()
            st.markdown('<p class="section-title">🔴 Escalations</p>', unsafe_allow_html=True)
            for e in final["escalations"]:
                st.markdown(
                    f'<div class="agent-card" style="border-color:#EF444466">'
                    f'<div style="font-size:0.82rem;color:#FCA5A5"><strong>{e["task_id"]}</strong> — {e["description"][:50]}</div>'
                    f'<div style="font-size:0.75rem;color:#8B949E;margin-top:4px">'
                    f'Owner: {e["original_owner"]} → Escalated to: <strong style="color:#F87171">{e["escalated_to"]}</strong> | {e["reason"]}'
                    f'</div></div>',
                    unsafe_allow_html=True)

    with right_col:
        # ── Ambiguity panel — FIXED ───────────────────────────
        pending_ambiguities = [
            a for a in final["ambiguities"]
            if a["task_id"] not in st.session_state.resolved_owners
        ]
        already_resolved = {
            k: v for k, v in st.session_state.resolved_owners.items()
        }

        if already_resolved:
            st.markdown('<p class="section-title">✅ Assigned by You</p>', unsafe_allow_html=True)
            for task_id, owner_name in already_resolved.items():
                st.markdown(
                    f'<div class="resolved-badge">✓ {task_id} → {owner_name}</div>',
                    unsafe_allow_html=True)
            st.divider()

        if pending_ambiguities:
            st.markdown('<p class="section-title">⚠️ Needs Your Input</p>', unsafe_allow_html=True)
            st.markdown('<p style="font-size:0.78rem;color:#F59E0B;margin-bottom:10px">These tasks have no clear owner. Assign them below.</p>', unsafe_allow_html=True)

            for amb in pending_ambiguities:
                with st.expander(f"⚠️ {amb['task_id']}: {amb['description'][:40]}..."):
                    st.markdown(
                        f'<div class="ambiguity-box"><h4>Why flagged?</h4><p>{amb["reason"]}</p></div>',
                        unsafe_allow_html=True)
                    selected = st.selectbox(
                        "Assign owner",
                        ["— select —", "Ansh", "Priya", "Rohan", "Arjun", "Meera", "Kiran", "Sneha"],
                        key=f"sel_{amb['task_id']}"
                    )
                    if st.button("✅ Confirm Assignment", key=f"btn_{amb['task_id']}"):
                        if selected != "— select —":
                            # ✅ Save to session_state — page won't reset
                            st.session_state.resolved_owners[amb["task_id"]] = selected
                            st.rerun()
                        else:
                            st.warning("Please select an owner first.")
        elif final["ambiguities"]:
            st.markdown('<p class="section-title">✅ All Ambiguities Resolved</p>', unsafe_allow_html=True)
            st.markdown('<p style="font-size:0.82rem;color:#22C55E">All flagged tasks have been assigned.</p>', unsafe_allow_html=True)

        st.divider()
        st.markdown('<p class="section-title">🔒 Audit Trail</p>', unsafe_allow_html=True)
        render_audit_logs()

        if final.get("summary_text"):
            st.divider()
            st.markdown('<p class="section-title">📧 Email Summary Sent</p>', unsafe_allow_html=True)
            st.text_area("Summary (sent to all participants)",
                         value=final["summary_text"], height=200, disabled=True)

else:
    # Only show empty state if pipeline has never run
    if not st.session_state.pipeline_ran:
        st.markdown("""
        <div style="text-align:center;padding:60px 20px;color:#8B949E">
            <div style="font-size:3rem;margin-bottom:16px">🧠</div>
            <div style="font-family:'JetBrains Mono',monospace;font-size:1rem;color:#60A5FA;margin-bottom:8px">
                Select a scenario and click Run MeetMind
            </div>
            <div style="font-size:0.85rem">The full 6-agent pipeline will execute autonomously</div>
        </div>""", unsafe_allow_html=True)