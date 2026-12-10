from utils.reporting import build_pdf_report


def test_pdf_report_escapes_untrusted_paragraph_text():
    records = [{"id": "one", "name": "student <script>.py", "language": "Python", "line_count": 1}]
    results = {"one": {
        "ast": {"parse_status": "native AST", "syntax_valid": True, "functions": 0,
                "loops": 0, "branches": 0, "parse_error": "bad <tag> & error"},
        "stylometry": {"stylometry_score": 10, "band": "Low", "signals": ["x < y"]},
        "risk": {"review_score": None, "band": "No evidence"},
        "llm": {"status": "not run", "summary": "summary <b>untrusted</b>"},
    }}
    output = build_pdf_report(records, results, [])
    assert output.startswith(b"%PDF")
    assert len(output) > 500


def test_pdf_report_includes_v1_v2_and_v3_comparison_columns():
    from io import BytesIO
    from pypdf import PdfReader

    records = [{"id": "one", "name": "a.py", "language": "Python", "line_count": 1}]
    results = {"one": {
        "ast": {"parse_status": "native Python AST", "syntax_valid": True},
        "stylometry": {"stylometry_score": 10, "band": "Low", "signals": []},
        "risk": {"review_score": 75, "band": "Moderate"},
        "llm": {"status": "not run"},
    }}
    comparisons = [{
        "file_a": "a.py", "file_b": "b.py", "similarity": 70.0,
        "similarity_v1": 70.0, "similarity_v2": 67.0, "similarity_v3": 82.0,
        "interpretation": "Moderate structural overlap",
    }]

    output = build_pdf_report(records, results, comparisons)
    text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(output)).pages)

    assert "V1" in text
    assert "V2 exp." in text
    assert "V3 exp." in text
    assert "82.0%" in text


def test_pdf_report_includes_fragment_locations_and_score():
    from io import BytesIO
    from pypdf import PdfReader

    item = {
        "file_a": "left.py", "file_b": "right.py", "similarity_v1": 88.5,
        "similarity_v1_raw": 88.5, "similarity_v4": 72.0,
        "fragment_a": {"name": "sum_values", "language": "Python", "start_line": 3, "end_line": 8},
        "fragment_b": {"name": "add_all", "language": "Python", "start_line": 5, "end_line": 10},
    }
    output = build_pdf_report([], {}, [], [item])
    text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(output)).pages)
    assert "Function and method fragment evidence" in text
    assert "sum_values" in text and "add_all" in text
    assert "3-8" in text and "5-10" in text and "88.5%" in text
    assert "V4 exp." in text and "72.0%" in text
