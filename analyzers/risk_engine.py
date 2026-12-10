def calculate_risk(signals: dict) -> dict:
    """Calculate a transparent review-priority indicator from structural evidence only.

    Stylometry is intentionally reported separately: it is not a validated
    plagiarism or AI-authorship signal and must not raise a misconduct score.
    """
    similarity = signals.get("max_similarity")
    syntax_valid = signals.get("syntax_valid", True)
    score = None if similarity is None else round(max(0.0, min(100.0, float(similarity))), 1)
    if score is None:
        band = "Insufficient structural evidence"
    elif score >= 80:
        band = "High similarity · manual review recommended"
    elif score >= 60:
        band = "Moderate similarity · inspect evidence"
    else:
        band = "Lower similarity in available comparisons"
    notes = [] if score is None else [f"Maximum pairwise structural similarity: {score:.1f}/100"]
    if syntax_valid is False:
        notes.append("Syntax/parser issue detected; structural results may be incomplete.")
    return {
        "review_score": score,
        "band": band,
        "evidence": notes,
        "stylometry_excluded": True,
        "disclaimer": "A review-priority indicator is not a finding of misconduct, plagiarism, or AI authorship. Stylometry is reported separately.",
    }
