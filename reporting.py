"""PDF export for the current shortlist."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from screening import decision, details


def report_pdf(state, people):
    out = BytesIO()
    doc = SimpleDocTemplate(
        out,
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=52,
        bottomMargin=48,
        title="TalentMatch AI | Candidate review",
    )
    styles = getSampleStyleSheet()
    teal = colors.HexColor("#096755")
    navy = colors.HexColor("#152941")
    styles["Heading1"].textColor = navy
    styles["Heading2"].textColor = teal
    styles["BodyText"].leading = 14

    def para(text, style="BodyText"):
        return Paragraph(escape(text.replace("**", "")), styles[style])

    def footer(canvas, doc):
        canvas.setFillColor(teal)
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(42, 809, "TALENTMATCH    /    RECRUITER WORKSPACE")
        canvas.drawString(
            42, 26, "Synthetic data    /    Advisory only    /    Human review required"
        )
        canvas.drawRightString(550, 26, str(doc.page))

    rows = state["shortlist"]
    req = state["requirements"]
    final = state["screening_round"] == 3
    story = [
        para("Candidate review", "Heading1"),
        para(
            f"Round {state['screening_round']}    |    {len(people)} screened    |    {len(state['ranked'])} eligible    |    {len(rows)} shortlisted"
        ),
        para(
            f"Role: {req['role'] or 'Any'}    |    Minimum years: {req['years'] or 0}"
        ),
        para(
            "Required: "
            + (", ".join(req["must"]) or "None")
            + "    |    Preferred: "
            + (", ".join(req["preferred"]) or "None")
        ),
        Spacer(1, 14),
    ]
    data = [["Rank", "Candidate", "Years", "Score / 100", "Assessment"]]
    for i, x in enumerate(rows, 1):
        data.append(
            [
                str(i),
                para(x["id"] + "  " + x["name"]),
                str(x["years"]),
                str(x["score"]),
                decision(x, req) if final else "Shortlisted",
            ]
        )
    table = Table(data, colWidths=[42, 195, 45, 77, 151], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.HexColor("#E8F5F0"), colors.white],
                ),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend(
        [
            table,
            Spacer(1, 10),
            para(
                "Scores reflect the selected criteria. Equal scores are ordered by ID. Listed skills may need interview verification."
            ),
        ]
    )
    for x in rows:
        lines = details(x, people[x["id"]], req, final).splitlines()
        story.append(
            KeepTogether(
                [
                    para(lines[0], "Heading2"),
                    *[para(line) for line in lines[1:]],
                    Spacer(1, 8),
                ]
            )
        )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()
