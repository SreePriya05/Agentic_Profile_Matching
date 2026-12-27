from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest
from docx import Document
from reportlab.pdfgen.canvas import Canvas

from matching_agent import build_agent, turn
from reporting import report_pdf
from resume_tools import Index, read_file
from screening import decision
from uploads import parse_upload


@pytest.mark.parametrize("ext", ["txt", "md", "docx", "pdf"])
def test_document(ext):
    lines = [
        "Demo Person",
        "Frontend Developer",
        "Experience: 4 years",
        "Skills: React, TypeScript",
        "Project: Shipped React dashboard",
    ]
    buf = BytesIO()
    if ext == "docx":
        doc = Document()
        for line in lines:
            doc.add_paragraph(line)
        doc.save(buf)
    elif ext == "pdf":
        page = Canvas(buf)
        for i, line in enumerate(lines):
            page.drawString(50, 750 - 20 * i, line)
        page.save()
    else:
        buf.write("\n".join(lines).encode())
    p = parse_upload(SimpleNamespace(name="demo." + ext, getvalue=buf.getvalue))
    assert p["years"] == 4 and p["projects"] == [lines[-1]]
    assert "TypeScript" in p["skills"]


def test_files():
    with pytest.raises(ValueError):
        read_file("../.env")
    with pytest.raises(ValueError):
        parse_upload(SimpleNamespace(name="demo.txt", getvalue=lambda: b"unknown"))


def test_user_flow():
    index = Index()
    graph = build_agent(index)

    def ask(query):
        return turn(graph, "flow", query)[0]

    s = ask("Find React developers with 3+ years")
    assert len({x["score"] for x in s["shortlist"]}) > 1
    assert ask("Why did John rank above Jane?")["report"].count("tie") == 1
    ask("Make TypeScript mandatory and give preference to AWS experience")
    s = ask("Reduce minimum to 2 years")
    assert "17 to 19" in s["report"]
    assert s["shortlist"][1]["name"] == "Kiran Patel"
    s = ask("Final recommendation")
    with pymupdf.open(stream=report_pdf(s, index.people), filetype="pdf") as pdf:
        body = " ".join(p.get_text() for p in pdf)
        assert all(x["name"] in body for x in s["shortlist"])
    assert (
        sum(
            decision(x, s["requirements"]) == "Hire recommendation"
            for x in s["shortlist"]
        )
        == 4
    )
    assert decision({"score": 60}, s["requirements"]) == "No hire at this stage"


def test_uploaded_session():
    file = Path("data/resumes/C001.md")
    graph = build_agent(
        Index(
            {
                "U001": parse_upload(
                    SimpleNamespace(name=file.name, getvalue=file.read_bytes)
                )
            }
        )
    )
    state, _ = turn(graph, "uploaded", "Find React developers")
    assert [x["id"] for x in state["shortlist"]] == ["U001"]
    assert (
        "U001"
        in turn(graph, "uploaded", "Interview questions for candidate 1")[0]["report"]
    )


def test_file_commands():
    graph = build_agent(Index())
    for prompt, term in [
        ("list files", "C100.md"),
        ("search files React", "C001.md"),
        ("read file C001", "John Smith"),
        ("file info C001", "bytes"),
        ("read file ../.env", "Specify"),
    ]:
        assert term in turn(graph, "files", prompt)[0]["report"]
