"""Explicit qualification rules for the fictional demo pool."""

import re

from generate_resumes import ROLES

SKILLS = sorted(
    {s for row in ROLES for s in (row[2] + " " + row[4]).split()}
    | {"Rust", "Go", "Scala", "C++", "Golang"}
)
ROLES_MAP = {r[0].rsplit(" ", 1)[0].lower(): r[0] for r in ROLES}


def mentions(text, s):
    return bool(re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", text, re.IGNORECASE))


def extract_requirements(jd: str):
    text = (
        jd.lower()
        .replace("react.js", "react")
        .replace("nodejs", "node.js")
        .replace("full-stack", "full stack")
    )
    years = re.search(r"(\d+)\s*\+?\s*(?:years?|yrs?)", text)
    role = next((v for k, v in ROLES_MAP.items() if mentions(text, k)), None)
    must = []
    preferred = []
    for part in re.split(
        r"[\n;]|[.](?=\s|$)|,\s*(?=prefer|nice|optional|mandatory|required)|\band\s+(?=give preference|prefer|require|make)",
        text,
    ):
        target = (
            preferred
            if re.search(r"prefer|nice.to.have|optional|bonus", part)
            else must
        )
        target.extend(s for s in SKILLS if mentions(part, s))
    return {
        "must": sorted(set(must)),
        "preferred": sorted(set(preferred) - set(must)),
        "years": int(years[1]) if years else None,
        "role": role,
    }


def merge(old, change, text):
    required = set(old["must"])
    preferred = set(old["preferred"])
    touched = set(change["must"] + change["preferred"])
    required -= touched
    preferred -= touched
    if not re.search(r"\b(remove|drop|ignore)\b", text, re.IGNORECASE):
        required.update(change["must"])
        preferred.update(change["preferred"])
    return {
        "must": sorted(required),
        "preferred": sorted(preferred),
        "years": old["years"] if change["years"] is None else change["years"],
        "role": change["role"] or old["role"],
    }


def gaps(p, r):
    missing = sorted(set(r["must"]) - set(p["skills"]))
    if p["years"] < (r["years"] or 0):
        missing.append(f"{r['years']} years")
    if r["role"] and r["role"] != p["role"]:
        missing.append(r["role"])
    return missing


def rank(people, r):
    rows = []
    for cid, p in people.items():
        if gaps(p, r):
            continue
        project = " ".join(p["projects"])
        wanted = r["must"] + r["preferred"]
        demonstrated = [s for s in wanted if mentions(project, s)]
        bonus = sorted(set(r["preferred"]) & set(p["skills"]))
        parts = {"Experience": (25 * min(p["years"] / max(5, r["years"] or 0), 1), 25)}
        if r["must"]:
            parts["Required"] = (40, 40)
        if r["preferred"]:
            parts["Preferred"] = (15 * len(bonus) / len(r["preferred"]), 15)
        if wanted:
            credit = sum(
                [0, 10, 15][
                    min(2, sum(mentions(line, skill) for line in set(p["projects"])))
                ]
                for skill in wanted
            )
            parts["Projects"] = (credit / len(wanted), 15)
        score = round(
            100 * sum(x for x, _ in parts.values()) / sum(y for _, y in parts.values()),
            1,
        )
        rows.append(
            {
                "id": cid,
                "name": p["name"],
                "score": score,
                "years": p["years"],
                "bonus": bonus,
                "demonstrated": demonstrated,
                "breakdown": ", ".join(
                    f"{key} {x:.1f}/{y}" for key, (x, y) in parts.items()
                ),
            }
        )
    return sorted(rows, key=lambda x: (-x["score"], x["id"]))


def decision(row, r):
    if row["score"] < 65:
        return "No hire at this stage"
    if set(r["must"]) - set(row["demonstrated"]) or row["score"] < 85:
        return "Review"
    return "Hire recommendation"


def details(row, p, r, final=False):
    absent = sorted(set(r["preferred"]) - set(p["skills"]))
    verify = sorted(set(r["must"]) - set(row["demonstrated"]))
    lines = [
        f"**{row['id']} · {row['name']} · {row['score']}/100**",
        f"Strengths — {p['years']} years in role. Project evidence for {', '.join(row['demonstrated']) or 'no requested skills'}.",
        f"Preferred skills missing from resume — {', '.join(absent) or 'none'}.",
        f"Required skills to verify in interview — {', '.join(verify) or 'none'}.",
        *[
            f"{row['id']}.md L{n} · {s}"
            for n, s in enumerate(p["lines"], 1)
            if s.startswith("Project:")
        ],
    ]
    unproven = sorted(set(r["preferred"]) - set(absent) - set(row["demonstrated"]))
    if unproven:
        lines.append("Listed without project evidence: " + ", ".join(unproven) + ".")
    if absent or verify or unproven:
        lines.append(
            "Suggested improvement — add project examples with measurable outcomes for "
            + ", ".join(verify + absent + unproven)
            + f". Explain your contribution and how you measured results in your {p['role']} role."
        )
    if final:
        lines.insert(
            1, f"**{decision(row, r)}** · {row['breakdown']}. Human review required."
        )
    return "  \n".join(lines)
