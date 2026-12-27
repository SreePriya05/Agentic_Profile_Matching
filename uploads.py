"""Local parsing for fictional resumes and job descriptions."""

import re
from io import BytesIO
from pathlib import Path

import pymupdf
from docx import Document

from screening import ROLES_MAP, SKILLS, mentions


def document(file):
    data = file.getvalue()
    if len(data) > 5_000_000:
        raise ValueError("Each file must be under 5 MB.")
    ext = Path(file.name).suffix.lower()
    if ext == ".pdf":
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            text = "\n".join(page.get_text() for page in pdf)
    elif ext == ".docx":
        doc = Document(BytesIO(data))
        text = "\n".join(
            [p.text for p in doc.paragraphs]
            + [c.text for table in doc.tables for row in table.rows for c in row.cells]
        )
    else:
        text = data.decode("utf-8-sig")
    if not text.strip() or len(text) > 60000:
        raise ValueError("Use a text-based file with 1 to 60,000 characters.")
    return text.strip()


def parse_upload(file):
    text = document(file)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    skills = [skill for skill in SKILLS if mentions(text, skill)]
    years = re.search(r"(?i)(\d{1,2})\+?\s*(?:years?|yrs?)\b", text)
    if not skills or not years:
        raise ValueError(
            "Include a recognised skill and explicit experience such as 3 years."
        )
    role = next((v for k, v in ROLES_MAP.items() if mentions(text, k)), "Unspecified")
    projects = [line for line in lines if line.startswith("Project:")]
    name = re.sub(r"[^\w .'-]", "", lines[0])[:55].strip() or "Applicant"
    normalized = [
        name,
        "Role: " + role,
        "Experience: " + years[1] + " years",
        "Skills: " + ", ".join(skills),
        *projects,
    ]
    return {
        "name": name,
        "role": role,
        "skills": skills,
        "years": int(years[1]),
        "projects": projects,
        "lines": normalized,
        "original": text,
        "file": file.name,
    }
