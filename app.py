"""Local recruiter workspace."""

import json
import sqlite3
from pathlib import Path
from uuid import uuid4

import streamlit as st
from langgraph.checkpoint.sqlite import SqliteSaver

from cohere_tools import Cohere
from matching_agent import build_agent, turn
from reporting import report_pdf
from resume_tools import Index
from screening import SKILLS, decision, details
from uploads import document, parse_upload

st.set_page_config(page_title="TalentMatch AI", page_icon="🔎", layout="wide")
st.markdown(
    """<style>
.block-container{padding-top:3.5rem;max-width:1440px}
[data-testid="stMetric"]{border:1px solid #b2bfc650;border-radius:14px;padding:12px 20px;background:#4389850b}
[data-testid="stMetricValue"]{font-weight:680}
[data-testid="stChatMessage"]{border-radius:14px}
h1,h2,h3{letter-spacing:-.035em}
</style>""",
    unsafe_allow_html=True,
)


@st.cache_resource
def load_agent():
    index = Index()
    saver = SqliteSaver(sqlite3.connect("storage/sessions.db", check_same_thread=False))
    language = Cohere()
    modes = {"Offline": build_agent(index, saver)}
    if language.key:
        modes["Cohere"] = build_agent(index, saver, language)
    return modes, index


def reset():
    st.session_state.thread = uuid4().hex
    st.session_state.trace = []


if "thread" not in st.session_state:
    reset()
graphs, index = load_agent()
formats = ["txt", "md", "pdf", "docx"]
submitted = None
with st.sidebar:
    st.header("TalentMatch AI")
    st.caption("RECRUITING   /   WORKSPACE")
    with st.expander("Import documents"):
        st.caption(
            "Fictional data only. Resume uploads replace the sample pool for this session and run offline. Use a name on line 1, explicit years, skills and Project: lines."
        )
        files = st.file_uploader("Resumes", type=formats, accept_multiple_files=True)
        if st.button("Use uploaded pool", disabled=not files):
            try:
                if len(files) > 100:
                    raise ValueError("Choose at most 100 files.")
                pool = Index(
                    {f"U{i:03}": parse_upload(f) for i, f in enumerate(files, 1)}
                )
                st.session_state.custom = (pool, build_agent(pool))
                reset()
            except Exception as exc:  # noqa: BLE001 - isolate malformed third-party documents
                st.error(
                    "Could not import. Check file format, experience and skills. "
                    + (str(exc) if isinstance(exc, ValueError) else "")
                )
        if "custom" in st.session_state and st.button("Restore sample pool"):
            del st.session_state.custom
            reset()
        jd = st.file_uploader("Job description", type=formats)
        if jd and st.button("Screen this job"):
            try:
                submitted = "Find candidates for " + document(jd)
            except Exception:  # noqa: BLE001 - reject malformed uploads
                st.error("Use a readable text, Markdown, PDF or Word document.")
    if "custom" in st.session_state:
        index, custom = st.session_state.custom
        graphs = {"Offline": custom}
        st.caption("Uploaded pool · citations use normalized profile lines.")
    mode = st.selectbox("Language mode", list(graphs))
    graph = graphs[mode]
    if mode == "Cohere":
        st.caption(
            "Prompts, criteria and relevant synthetic profile details go to Cohere. Scoring stays local."
        )
    elif len(graphs) == 1 and "custom" not in st.session_state:
        st.caption("Set COHERE_API_KEY to enable Cohere.")
    if st.button("New search session", width="stretch"):
        reset()
    thread = st.session_state.thread
    snapshot = graph.get_state({"configurable": {"thread_id": thread}})
    state = snapshot.values
    ended = bool(state) and not snapshot.next
    if state.get("backend") == "Offline fallback":
        st.warning(
            "Cohere unavailable or invalid response. Local rules handled this request."
        )
    elif state.get("backend"):
        st.caption("Last response: " + state["backend"])
    req = state.get("requirements", {})
    rows = state.get("shortlist", [])
    stage = state.get("screening_round", 0)
    st.subheader("Job requirements")
    st.write(req.get("role") or "Any role", " · ", req.get("years") or 0, "+ years")
    for key, label in [("must", "Required"), ("preferred", "Preferred")]:
        st.caption(label)
        st.write(", ".join(req.get(key, [])) or "—")
    with st.expander("Recognised skills"):
        st.write(", ".join(SKILLS))
    if rows:
        st.download_button(
            "Download shortlist PDF",
            report_pdf(state, index.people),
            "talentmatch.pdf",
            "application/pdf",
            width="stretch",
        )
    if state.get("report"):
        st.download_button("Latest reply · Markdown", state["report"], "response.md")
    st.caption("Synthetic data only · Human review required")
st.title("Candidate screening")
st.caption(
    "Review the search criteria and supporting evidence before making a decision."
)
for col, label, num in zip(
    st.columns(4),
    ["Resumes", "Eligible", "Shortlist", "Screening round"],
    [len(index.people), len(state.get("ranked", [])), len(rows), f"{stage} / 3"],
):
    col.metric(label, num)
st.progress(
    stage / 3,
    text=[
        "Ready for a job description",
        "Initial shortlist",
        "Evidence review",
        "Advisory recommendations",
    ][stage],
)
chat, ranking, workflow, quality = st.tabs(
    ["Recruiter chat", "Shortlist", "Agent workflow", "Evaluation"]
)
with ranking:
    if not rows:
        st.info("Run a search to see candidate evidence here.")
    else:
        old = {x["id"]: i for i, x in enumerate(state.get("previous", []), 1)}
        data = []
        for i, x in enumerate(rows, 1):
            cid = x["id"]
            delta = old.get(cid, i) - i
            data.append(
                {
                    "Rank": i,
                    "Name": x["name"],
                    "Change": f"{delta:+}" if cid in old else ("New" if old else "—"),
                    "Years": x["years"],
                    "Score": x["score"],
                    "Assessment": decision(x, req) if stage == 3 else "Shortlisted",
                }
            )
        st.dataframe(
            data,
            hide_index=True,
            width="stretch",
            column_config={
                "Score": st.column_config.ProgressColumn(
                    "Match / 100", min_value=0, max_value=100, format="%.1f"
                )
            },
        )
        for x in rows:
            cid = x["id"]
            p = index.people[cid]
            with st.expander(f"{cid}  ·  {x['name']}  /  {x['score']}"):
                st.markdown(details(x, p, req, stage == 3))
                st.caption(p.get("file", cid + ".md"))
                st.code(
                    "\n".join(p["lines"]),
                    language=None,
                    line_numbers=True,
                    wrap_lines=True,
                )
                if "original" in p:
                    st.text(p["original"])
with workflow:
    st.subheader("Last request")
    if st.session_state.trace:
        st.code(
            " → ".join(
                st.session_state.trace + ([] if ended else ["awaiting feedback"])
            ),
            wrap_lines=True,
        )
    else:
        st.caption("Run a search to trace the completed nodes.")
    st.image(Path("docs/workflow.svg").read_text(encoding="utf8"), width="stretch")
with quality:
    st.subheader("Sample pool checks")
    path = Path("evals/results.json")
    if path.exists():
        tests = json.loads(path.read_text())
        st.metric(
            "Conversation scenarios passed",
            f"{sum(t['Passed'] for t in tests)} / {len(tests)}",
        )
        st.dataframe(tests, hide_index=True, width="stretch")
        st.caption(
            "Saved offline evaluation on the included fictional resumes. Run python evaluate.py to refresh."
        )
    else:
        st.caption("Run python evaluate.py to generate the evaluation.")
with chat:
    messages = state.get("messages", [])
    if not messages:
        st.subheader("Who are you looking for?")
        st.write("Paste a job description below or start with a sample search.")
    for msg in messages:
        with st.chat_message("user" if msg.type == "human" else "assistant"):
            if msg.type == "human":
                st.text(msg.content)
            elif msg.content.startswith(
                ("### Detailed screening", "### Advisory recommendations")
            ):
                heading, *sections = msg.content.split("\n\n")
                st.markdown(heading)
                summary = []
                for section in sections:
                    header, *lines = section.splitlines()
                    if not lines:
                        continue
                    summary.append(
                        {
                            "Candidate": header.strip("* "),
                            "Result": lines[0].split("·")[0].strip("* ")
                            if "Advisory" in heading
                            else lines[0],
                        }
                    )
                st.dataframe(summary, hide_index=True, width="stretch")
                for section in sections:
                    with st.expander(section.splitlines()[0].strip("* ")):
                        st.markdown(section)
            elif "**Changes since the last search**" in msg.content:
                main, changes = msg.content.split(
                    "**Changes since the last search**", 1
                )
                st.markdown(main)
                changes, _, evidence = changes.partition("**Retrieved evidence**")
                st.markdown(changes.strip().split("\n\n")[0])
                with st.expander("All ranking changes and evidence"):
                    st.markdown(changes + "\n\n" + evidence)
            else:
                st.markdown(msg.content)
    choice = None
    if ended:
        st.info("Session finished. Start a new search session to continue.")
    else:
        options = (
            ["Find React developers with 3+ years", "Find Python developers with SQL"]
            if not rows
            else [
                "Compare top 3",
                "Make TypeScript mandatory",
                "Deep screening",
                "Final recommendation",
            ]
        )
        for col, label in zip(st.columns(len(options)), options):
            if col.button(label, width="stretch"):
                choice = label
query = (
    st.chat_input("Paste a job description or ask a follow-up", disabled=ended)
    or choice
    or submitted
)
if query:
    with st.spinner("Checking resume evidence…"):
        _, st.session_state.trace = turn(graph, thread, query)
    st.rerun()
