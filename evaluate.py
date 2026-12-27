"""Independent offline scenario checks for the bundled demonstration data."""

import json
from pathlib import Path

from matching_agent import build_agent, turn
from reporting import report_pdf
from resume_tools import Index


def evaluate():
    index = Index()
    graph = build_agent(index)
    results = []
    first = "Find React developers with 3+ years"
    refine = "Make TypeScript mandatory and give preference to AWS experience"
    cases = [
        (
            "React search",
            [first],
            lambda s: len(s["ranked"]) == 34 and len(s["shortlist"]) == 10,
        ),
        (
            "Comparison",
            [first, "Compare top 3"],
            lambda s: all(x["name"] in s["report"] for x in s["shortlist"][:3]),
        ),
        (
            "Explain equal scores",
            [first, "Why did John rank higher than Jane?"],
            lambda s: "tie" in s["report"],
        ),
        (
            "Refine",
            [first, refine],
            lambda s: len(s["ranked"]) == 17 and "C001 removed" in s["report"],
        ),
        (
            "Retain skills",
            [first, refine, "Reduce minimum to 2 years"],
            lambda s: (
                len(s["ranked"]) == 19 and s["requirements"]["preferred"] == ["AWS"]
            ),
        ),
        (
            "Interview",
            [first, "Generate interview questions for candidate 2"],
            lambda s: "Jane Smith" in s["report"],
        ),
        (
            "No results",
            [first, "Find Rust developers with 15 years"],
            lambda s: not s["ranked"] and "No matches" in s["report"],
        ),
        (
            "Full screening",
            [
                first,
                refine,
                "Reduce minimum to 2 years",
                "Deep screening",
                "Final recommendation",
            ],
            lambda s: (
                s["screening_round"] == 3
                and len(s["analysis"]) == 10
                and s["report"].count("Human review") == 10
            ),
        ),
    ]
    for name, flow, check in cases:
        for prompt in flow:
            s, _ = turn(graph, name, prompt)
        results.append(
            {
                "Scenario": name,
                "Turns": len(flow),
                "Eligible": len(s["ranked"]),
                "Passed": check(s),
            }
        )
        print(name, results[-1]["Passed"])
    Path("evals").mkdir(exist_ok=True)
    Path("evals/results.json").write_text(json.dumps(results, indent=2))
    Path("evals/flows.json").write_text(
        json.dumps({name: flow for name, flow, _ in cases}, indent=2)
    )
    Path("output/pdf").mkdir(exist_ok=True, parents=True)
    Path("output/pdf/shortlist.pdf").write_bytes(report_pdf(s, index.people))
    print([(x["id"], x["score"]) for x in s["shortlist"]])
    if not all(x["Passed"] for x in results):
        raise SystemExit(1)


if __name__ == "__main__":
    evaluate()
