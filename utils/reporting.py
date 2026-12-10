from io import BytesIO
from datetime import datetime, timezone
from xml.sax.saxutils import escape


def _percent(value):
    return "—" if value is None else f"{value}%"


def build_pdf_report(records: list[dict], results: dict, comparisons: list[dict], fragment_comparisons: list[dict] | None = None) -> bytes:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    except ImportError as exc:
        raise RuntimeError("PDF reports require reportlab. Install requirements.txt.") from exc

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=16*mm, leftMargin=16*mm, topMargin=15*mm, bottomMargin=15*mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SmallCIA", parent=styles["BodyText"], fontSize=8, leading=11))
    story = [
        Paragraph("Student Code Integrity Auditor", styles["Title"]),
        Paragraph("Faculty review report · generated " + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), styles["SmallCIA"]),
        Spacer(1, 8*mm),
        Paragraph("Important interpretation", styles["Heading2"]),
        Paragraph("This report contains static-analysis evidence and heuristic indicators. Similarity does not by itself prove plagiarism. Stylometric signals cannot reliably establish AI authorship. Human review and student context are required. V1 is the default review-priority input; V2 and V3 are experimental comparison candidates only.", styles["BodyText"]),
        Spacer(1, 5*mm),
        Paragraph("Submission summary", styles["Heading2"]),
    ]
    rows = [["File", "Language", "Lines", "AST status", "Style signal", "Review score"]]
    for rec in records:
        res = results.get(rec["id"], {})
        ast_data = res.get("ast", {})
        style_data = res.get("stylometry", {})
        risk = res.get("risk", {})
        rows.append([
            rec["name"][:28], rec["language"], str(rec["line_count"]),
            ast_data.get("parse_status", "Not run")[:18],
            str(style_data.get("stylometry_score", "—")),
            str(risk.get("review_score", "—")),
        ])
    table = Table(rows, repeatRows=1, colWidths=[48*mm, 22*mm, 13*mm, 36*mm, 24*mm, 25*mm])
    table.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#20252b")),
        ("TEXTCOLOR",(0,0),(-1,0),colors.white),
        ("GRID",(0,0),(-1,-1),.35,colors.HexColor("#c9ced4")),
        ("FONTSIZE",(0,0),(-1,-1),7), ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f3f5f7")]),
        ("TOPPADDING",(0,0),(-1,-1),5), ("BOTTOMPADDING",(0,0),(-1,-1),5),
    ]))
    story += [table, Spacer(1, 6*mm), Paragraph("Per-file findings", styles["Heading2"])]
    for rec in records:
        res = results.get(rec["id"])
        if not res:
            continue
        story.append(Paragraph(escape(str(rec["name"])), styles["Heading3"]))
        ast_data = res.get("ast", {})
        style_data = res.get("stylometry", {})
        risk = res.get("risk", {})
        llm = res.get("llm", {})
        story.append(Paragraph(
            escape(f"Parser: {ast_data.get('parse_status','—')} · Syntax valid: {ast_data.get('syntax_valid','—')} · "
            f"Functions: {ast_data.get('functions',0)} · Loops: {ast_data.get('loops',0)} · "
            f"Branches: {ast_data.get('branches',0)}"),
            styles["SmallCIA"]))
        story.append(Paragraph(
            escape(f"Stylometry indicator: {style_data.get('stylometry_score','—')}/100 ({style_data.get('band','—')}). "
            + "Signals: " + "; ".join(map(str, style_data.get("signals", [])))),
            styles["SmallCIA"]))
        story.append(Paragraph(
            escape(f"Review priority: {risk.get('review_score','—')} ({risk.get('band','—')}). "
            f"LLM review: {llm.get('status','not run')}."),
            styles["SmallCIA"]))
        pep8 = style_data.get("pep8", {})
        if rec.get("language") == "Python":
            pep8_text = (f"PEP-8 diagnostics: {pep8.get('error_count')} issue(s)." if pep8.get("available")
                         else f"PEP-8 diagnostics: unavailable ({pep8.get('note', 'checker not installed')}).")
            story.append(Paragraph(escape(pep8_text), styles["SmallCIA"]))
        if ast_data.get("parse_error"):
            story.append(Paragraph(escape("Parser note: " + str(ast_data["parse_error"])), styles["SmallCIA"]))
        if llm.get("summary"):
            story.append(Paragraph(escape("LLM summary: " + str(llm["summary"])), styles["SmallCIA"]))
        story.append(Spacer(1, 3*mm))
    if comparisons:
        story.append(Paragraph("Cross-submission structural comparisons", styles["Heading2"]))
        comp_rows = [["File A", "File B", "V1", "V2 exp.", "V3 exp.", "Interpretation"]]
        for c in comparisons:
            comp_rows.append([
                str(c.get("file_a", "—"))[:22], str(c.get("file_b", "—"))[:22],
                _percent(c.get("similarity_v1", c.get("similarity"))),
                _percent(c.get("similarity_v2")), _percent(c.get("similarity_v3")),
                str(c.get("interpretation_v1", c.get("interpretation", "—")))[:40],
            ])
        comp_table = Table(comp_rows, repeatRows=1, colWidths=[34*mm,34*mm,17*mm,19*mm,19*mm,48*mm])
        comp_table.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#20252b")),("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("GRID",(0,0),(-1,-1),.35,colors.HexColor("#c9ced4")),("FONTSIZE",(0,0),(-1,-1),7),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f3f5f7")]),
        ]))
        story.append(comp_table)
    if fragment_comparisons:
        story.append(Spacer(1, 5*mm))
        story.append(Paragraph("Function and method fragment evidence", styles["Heading2"]))
        story.append(Paragraph(
            "V1 is the preserved raw fragment score. V4 is an experimental semantic-feature candidate and is separate from review priority; neither score determines misconduct.",
            styles["SmallCIA"],
        ))
        fragment_rows = [["File A / fragment", "File B / fragment", "Lang.", "V1 raw", "V4 exp."]]
        for item in fragment_comparisons:
            left, right = item.get("fragment_a", {}), item.get("fragment_b", {})
            fragment_rows.append([
                f"{item.get('file_a', '')} · {left.get('name', '')} ({left.get('start_line', '—')}-{left.get('end_line', '—')})",
                f"{item.get('file_b', '')} · {right.get('name', '')} ({right.get('start_line', '—')}-{right.get('end_line', '—')})",
                str(left.get("language", "")), _percent(item.get("similarity_v1_raw", item.get("similarity_v1", item.get("similarity")))),
                _percent(item.get("similarity_v4")),
            ])
        fragment_table = Table(fragment_rows, repeatRows=1, colWidths=[62*mm, 62*mm, 17*mm, 18*mm, 20*mm])
        fragment_table.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#20252b")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("GRID",(0,0),(-1,-1),.35,colors.HexColor("#c9ced4")),
            ("FONTSIZE",(0,0),(-1,-1),6.5), ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f3f5f7")]),
        ]))
        story.append(fragment_table)
    doc.build(story)
    return buffer.getvalue()
