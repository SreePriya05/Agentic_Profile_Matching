"""TalentMatch AI – checkpointed recruiter workflow."""

import re
from typing import Annotated, TypedDict

import httpx
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command, interrupt

from resume_tools import (
    get_file_metadata,
    list_files,
    read_file,
    search_files,
    write_report,
)
from screening import details, extract_requirements, gaps, mentions, merge, rank


class AgentState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    backend: str
    change: dict
    query: str
    jd: str
    intent: str
    requirements: dict
    previous_requirements: dict
    evidence: dict
    ranked: list
    previous: list
    shortlist: list
    analysis: list
    screening_round: int
    report: str


class CandidateTools:
    def __init__(self, index):
        self.people = index.people

    def compare_candidates(self, candidate_ids: list):
        lines = ["Candidate | Role | Years | Skills (L4)", "---|---|---|---"]
        for cid in candidate_ids:
            p = self.people[cid]
            lines.append(
                f"{cid} {p['name']} | {p['role']} | {p['years']} | {', '.join(p['skills'])}"
            )
        return "\n".join(lines)

    def generate_interview_questions(self, candidate_id: str):
        p = self.people[candidate_id]
        if len(p["skills"]) < 3 or not p["projects"]:
            return f"**{p['name']}**\n\n1. What did you build with {p['skills'][0]}?\n2. What trade-offs did you evaluate?\n3. How did you measure the result?"
        return (
            f"**{p['name']} · {candidate_id}.md L4–6**\n\n"
            f"1. {p['projects'][0][9:]} What was your contribution?\n"
            f"2. What trade-offs did you encounter using {p['skills'][2]} with {p['skills'][0]}?\n"
            f"3. How did you test the {p['skills'][1]} integration and measure its impact?"
        )


def resolve(q, rows):
    ids = [x["id"] for x in rows if any(mentions(q, v) for v in [x["id"], x["name"]])]
    if ids:
        return ids
    for name in dict.fromkeys(x["name"].split()[0] for x in rows):
        if mentions(q, name):
            options = [x["id"] for x in rows if x["name"].split()[0] == name]
            if len(options) > 1:
                return []
            ids.extend(options)
    if ids:
        return ids
    m = re.search(r"(?:candidate|rank|#)\s*#?(\d+)", q)
    if m and 1 <= int(m[1]) <= len(rows):
        return [rows[int(m[1]) - 1]["id"]]
    if "top" in q or "first" in q:
        m = re.search(r"top\s*(\d+)", q)
        return [
            x["id"] for x in rows[: int(m[1]) if m else (3 if "compare" in q else 1)]
        ]
    return []


def identify(s):
    q = s["query"].lower().strip()
    intent = "refine" if s.get("requirements") else "new"
    if q in ("end", "finish", "done", "quit"):
        intent = "end"
    elif re.search(r"^((new|find|search|looking)\b|show me candidates)", q):
        intent = "new"
    elif "interview" in q or "questions" in q:
        intent = "questions"
    elif "compare" in q or "side by side" in q:
        intent = "compare"
    elif "why" in q or "explain" in q:
        intent = "explain"
    elif re.search(r"final|recommend|round 3|hire", q):
        intent = "final"
    elif re.search(r"deep|detailed|round 2|second round", q):
        intent = "deep"
    elif re.search(r"top\s*\d+|shortlist", q):
        intent = "show"
    return {"intent": intent, "messages": [("user", s["query"])]}


def parse(s):
    return {"jd": s["query"] if s["intent"] == "new" else s.get("jd", s["query"])}


def extract(s):
    q = s["query"]
    change = s.get("change") or {}
    delta = (
        {key: change[key] for key in ("must", "preferred", "years", "role")}
        if change
        else extract_requirements(q)
    )
    removed = set(change.get("remove", []))
    if not removed and not any(v is not None and v != [] for v in delta.values()):
        return {
            "intent": "clarify",
            "report": "Please specify a supported skill, role or years of experience. Your previous search is unchanged.",
        }
    old = s.get("requirements", {}) if s["intent"] == "refine" else {}
    r = merge(old, delta, "" if change else q) if old else delta
    for field in ("must", "preferred"):
        r[field] = sorted(set(r[field]) - removed)
    return {
        "requirements": r,
        "previous_requirements": old,
        "previous": s.get("ranked", []) if old else [],
        "analysis": [],
        "screening_round": 1,
    }


def ranking_report(s, people):
    rows = s["shortlist"]
    r = s["requirements"]
    lines = [
        f"Screened **{len(people)}** resumes · **{len(s['ranked'])}** eligible · showing **{len(rows)}**.",
        f"Required — {', '.join(r['must']) or 'none'} · Preferred — {', '.join(r['preferred']) or 'none'} · Minimum years — {r['years'] or 0} · Role — {r['role'] or 'any'}",
    ]
    if not rows:
        lines.append(
            "No matches. Try lowering the experience minimum or removing a requirement."
        )
    if rows:
        lines.append(
            "Rank | Candidate | Years | Score / 100\n---|---|---|---\n"
            + "\n".join(
                f"{i} | {x['id']} {x['name']} | {x['years']} | {x['score']}"
                for i, x in enumerate(rows, 1)
            )
        )
    if s["previous_requirements"]:
        old = {x["id"]: (i, x) for i, x in enumerate(s["previous"], 1)}
        new = {x["id"]: (i, x) for i, x in enumerate(s["ranked"], 1)}
        lines.append("**Changes since the last search**")
        if s["previous"][:10] == s["ranked"][:10]:
            lines.append(
                f"Top 10 unchanged. Eligible pool changed from {len(old)} to {len(new)}."
            )
        for cid in dict.fromkeys(list(old)[:10] + list(new)[:10]):
            if cid not in new:
                lines.append(
                    f"{cid} removed · missing evidence for "
                    + ", ".join(gaps(people[cid], r))
                )
            elif cid not in old:
                lines.append(
                    f"{cid} now qualifies at #{new[cid][0]} · {new[cid][1]['breakdown']}"
                )
            elif old[cid] != new[cid]:
                i, a = old[cid]
                j, b = new[cid]
                lines.append(
                    f"{cid} #{i} → #{j} · {a['score']} → {b['score']} · {b['breakdown']}. Project evidence covers {', '.join(b['demonstrated']) or 'none of the requested skills'}."
                )
    if rows:
        lines.append(
            "**Retrieved evidence**\n\n"
            + "\n\n".join(s["evidence"][x["id"]] for x in rows[:3])
        )
    return {"report": "\n\n".join(lines)}


SERVICE_ERRORS = (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError)


def build_agent(index, checkpointer=None, language=None):
    def interpret(s):
        result = {**identify(s), "change": {}, "backend": "Offline"}
        if (
            s["query"]
            .lower()
            .startswith(
                (
                    "list files",
                    "search files ",
                    "read file ",
                    "file info ",
                    "save report",
                )
            )
        ):
            result["intent"] = "files"
            return result
        if not language or result["intent"] == "end":
            return result
        try:
            change = language.interpret(
                s["query"], s.get("requirements", {})
            ).model_dump()
            local = extract_requirements(s["query"])
            if not local["role"]:
                change["role"] = None
            if local["years"] is not None:
                change["years"] = local["years"]
            if change["intent"] in ("new", "refine"):
                explicit = set(local["must"] + local["preferred"])
                if explicit - set(
                    change["must"] + change["preferred"] + change["remove"]
                ):
                    raise ValueError("Missing explicit skills")
            if change["intent"] == "clarify":
                result["report"] = (
                    "Please clarify your request using the supported roles and skills. Your current requirements are unchanged."
                )
            result.update(intent=change["intent"], change=change, backend="Cohere")
        except SERVICE_ERRORS:
            result["backend"] = "Offline fallback"
        return result

    people = index.people
    tools = CandidateTools(index)
    g = StateGraph(AgentState)

    def search(s):
        r = s["requirements"]
        return {
            "evidence": index.search_resumes(
                " ".join(
                    [
                        *r["must"],
                        *r["preferred"],
                        r["role"] or "",
                        str(r["years"] or ""),
                    ]
                )
            )
        }

    def ranking(s):
        rows = rank(people, s["requirements"])
        return {"ranked": rows, "shortlist": rows[:10]}

    def file_tools(s):
        if any("original" in p for p in people.values()):
            return {"report": "File commands are available only for the sample pool."}
        q = s["query"].strip()
        command, _, arg = q.partition(" ")
        arg = arg.partition(" ")[2].strip()
        if command.lower() == "list":
            return {"report": ", ".join(list_files())}
        if command.lower() == "search":
            return {"report": ", ".join(search_files(arg)) or "No matching files."}
        if command.lower() == "save":
            if not s.get("report"):
                return {"report": "Run a search first."}
            return {"report": "Saved " + str(write_report(s["report"]))}
        name = arg.removesuffix(".md").upper() + ".md"
        if name not in list_files():
            return {"report": "Specify a sample ID such as C001."}
        return {
            "report": read_file(name)
            if command.lower() == "read"
            else str(get_file_metadata(name))
        }

    def followup(s):
        if s["intent"] == "files":
            return file_tools(s)
        if not s.get("shortlist"):
            return {"report": "Start with a search that returns matches."}
        rows = s["ranked"]
        q = s["query"].lower()
        action = s["intent"]
        ids = resolve(q, s["shortlist"]) or resolve(q, rows)
        if action == "show" and not ids:
            ids = [x["id"] for x in s["shortlist"]]
        if not ids or (action == "compare" and len(ids) < 2):
            return {
                "report": "Specify eligible candidate IDs, for example "
                + ", ".join(x["id"] for x in rows[:2])
                + ". First names may be ambiguous."
            }
        if action == "questions":
            if s["backend"] == "Cohere":
                try:
                    p = people[ids[0]]
                    questions = language.questions(p, s["requirements"])
                    return {
                        "report": f"**{p['name']} | {ids[0]}.md L4-6**\n\n{questions}"
                    }
                except SERVICE_ERRORS:
                    return {
                        "backend": "Offline fallback",
                        "report": tools.generate_interview_questions(ids[0]),
                    }
            return {"report": tools.generate_interview_questions(ids[0])}
        selected = [x for x in rows if x["id"] in ids]
        evidence = "\n\n".join(
            f"**#{rows.index(x) + 1} {x['id']} {x['name']} · {x['score']}** — {x['breakdown']}  \n{s['evidence'][x['id']]}"
            for x in selected
        )
        if action == "explain":
            reason = "Equal scores are ordered by candidate ID."
            if len(selected) == 2:
                a, b = selected
                reason = (
                    "Equal scores, so candidate ID broke the tie."
                    if a["score"] == b["score"]
                    else f"{a['id']} leads by {a['score'] - b['score']:.1f} points."
                )

            status = s["backend"]
            if status == "Cohere":
                try:
                    summary = language.explain(selected[:5], s["requirements"])
                    reason = summary
                except SERVICE_ERRORS:
                    status = "Offline fallback"
            return {
                "backend": status,
                "report": reason + "\n\n" + evidence,
            }
        return {"report": tools.compare_candidates(ids) + "\n\n" + evidence}

    def deep(s):
        analysis = [
            details(x, people[x["id"]], s["requirements"]) for x in s["shortlist"]
        ]
        return {
            "analysis": analysis,
            "screening_round": 2,
            "report": "### Detailed screening\n\n" + "\n\n".join(analysis),
        }

    def final(s):
        return {
            "screening_round": 3,
            "report": "### Advisory recommendations\n\n"
            + "\n\n".join(
                details(x, people[x["id"]], s["requirements"], True)
                for x in s["shortlist"]
            ),
        }

    def route(s):
        if s["intent"] == "clarify":
            return "respond"
        if s["intent"] == "end":
            return END
        if s["intent"] in ("new", "refine"):
            return "parse_jd"
        if s["intent"] in ("deep", "final") and s.get("shortlist"):
            return "deep_screening"
        return "candidate_tools"

    def feedback(s):
        return {"query": interrupt(s["report"])}

    for name, fn in [
        ("identify_intent", interpret),
        ("parse_jd", parse),
        ("extract_requirements", extract),
        ("search_resumes", search),
        ("rank_candidates", ranking),
        ("generate_report", lambda s: ranking_report(s, people)),
        ("candidate_tools", followup),
        ("deep_screening", deep),
        ("recommend", final),
        ("respond", lambda s: {"messages": [("assistant", s["report"])]}),
        ("human_feedback", feedback),
    ]:
        g.add_node(name, fn)
    g.add_edge(START, "identify_intent")
    g.add_conditional_edges(
        "identify_intent",
        route,
        ["parse_jd", "deep_screening", "candidate_tools", "respond", END],
    )
    g.add_edge("parse_jd", "extract_requirements")
    g.add_conditional_edges(
        "extract_requirements",
        lambda s: "respond" if s["intent"] == "clarify" else "search_resumes",
        ["respond", "search_resumes"],
    )
    g.add_edge("search_resumes", "rank_candidates")
    g.add_edge("rank_candidates", "generate_report")
    g.add_conditional_edges(
        "deep_screening",
        lambda s: "recommend" if s["intent"] == "final" else "respond",
        ["recommend", "respond"],
    )
    for node in ("recommend", "generate_report", "candidate_tools"):
        g.add_edge(node, "respond")
    g.add_edge("respond", "human_feedback")
    g.add_edge("human_feedback", "identify_intent")
    return g.compile(checkpointer=checkpointer or InMemorySaver())


def turn(graph, thread, query):
    config = {"configurable": {"thread_id": thread}}
    start = Command(resume=query) if graph.get_state(config).next else {"query": query}
    trace = [
        next(iter(event))
        for event in graph.stream(start, config, stream_mode="updates")
        if "__interrupt__" not in event
    ]
    return graph.get_state(config).values, trace
