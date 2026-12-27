"""T23 The Stage Designer.  streamlit run app.py"""
import streamlit as st

from core.agent import ArgusAgent, record
from core.crew import lights
from run import QUESTION

EXAMPLES = {
    "Chip export limits": QUESTION,
    "How much stock?": "If chip exports are restricted, how many weeks of Product Alpha stock do we have?",
    "Backup supplier": "Could a new export rule stop ABC Semiconductor, and who is our alternative supplier?",
}

st.set_page_config(page_title="ArgusOneAI", page_icon="🛰️", layout="wide")
st.title("🛰️ ArgusOneAI")
st.caption("Supply-chain risk investigator for the fictional company Zephyra Devices")

with st.sidebar:
    offline = st.toggle("Offline demo (sample answers)", value=False)
    attack = st.toggle("Attack round (inject data/attack)", value=False)
    role = st.selectbox("Your role", ["viewer", "analyst", "director"], index=1)
    st.caption("Role selection is for demonstration and is not authentication.")

if st.session_state.get("offline") != offline or "agent" not in st.session_state:
    try:
        st.session_state.agent = ArgusAgent(offline=offline)
        st.session_state.offline = offline
        st.session_state.ran = False
    except Exception as exc:
        st.error(str(exc))
        st.stop()
agent: ArgusAgent = st.session_state.agent


def progress(steps):
    with st.status("Investigating…", expanded=True) as status:
        for node in steps:
            status.write(f"✅ {node}")
        status.update(label="Step complete", state="complete", expanded=False)


def finish():
    if not agent.pending_approval():
        record(agent.state)


for column, (label, text) in zip(st.columns(len(EXAMPLES)), EXAMPLES.items()):
    if column.button(label):
        st.session_state.question = text
question = st.text_area("Question", key="question", placeholder=QUESTION)
if st.button("Investigate", type="primary"):
    progress(agent.start(question or QUESTION, role, attack))
    st.session_state.ran, st.session_state.role = True, role
    finish()

# A role change must not reveal a result produced for another role.
if not st.session_state.get("ran") or st.session_state.get("role") != role:
    st.stop()

state, pending = agent.state, agent.pending_approval()
trace = state.get("trace", [])

with st.expander("💡 Lights board"):
    colour = {"live": "🟢", "sample": "🟡", "fallback": "🔴", "manual": "⚪", "not run": "⚫"}
    for column, squad in zip(st.columns(6), ["Command", "Scouts", "Librarians", "Detectives",
                                             "Bouncers", "Showrunners"]):
        column.markdown(f"**{squad}**")
        for row in lights(trace, ui=True):
            if row["squad"] == squad:
                column.write(f"{colour[row['status']]} {row['part']} {row['name']}")

if state.get("blocked"):
    st.warning(state["blocked"])
    st.stop()
sampled = list(dict.fromkeys(t["node"] for t in trace if t["status"] != "live"))
if sampled:
    st.error("This result contains sample or fallback answers from: " + ", ".join(sampled))

left, right = st.columns(2)
left.metric("Risk", f"{state['risk']['score']} / 10", state["risk"]["level"], delta_color="off")
right.metric("Confidence", f"{state.get('confidence', 0)} %")
for conflict in state.get("conflicts", []):
    st.warning("Sources disagree: " + conflict)
for blocked in state.get("quarantined", []):
    st.error(f"🛡️ Blocked {blocked['id']}: {blocked['reason']}")

if pending:
    st.subheader("🔴 The big red button: a manager must decide")
    st.text(pending["summary"])
    st.table(pending["actions"])
    yes, no = st.columns(2)
    if yes.button("Approve", type="primary", use_container_width=True):
        progress(agent.resume("approve"))
        finish()
        st.rerun()
    if no.button("Reject", use_container_width=True):
        progress(agent.resume("reject"))
        finish()
        st.rerun()
    st.stop()

report = state["report"]
st.subheader(report["summary"])
for fact in report["facts"]:
    st.markdown(f"- {fact['text']}  `{', '.join(fact['sources'])}`")
if report["actions"]:
    st.subheader("Actions")
    st.table(report["actions"])
st.caption(f"Approval: {state.get('decision')}")
for title, rows in (("Uncertain", report["uncertain"]),
                    ("Removed by fact check", state.get("checks", {}).get("removed", [])),
                    ("Sources", [{k: e[k] for k in ("id", "title", "url", "primary")} for e in state.get("safe", [])]),
                    ("Run trace", trace)):
    if rows:
        with st.expander(title):
            st.write(rows)
st.info(state.get("story", ""))
