"""Run the expanded, labelled V1/V2/V3 similarity benchmark.

Usage: python -m benchmarks.run_expanded [--output path]
All comparisons require valid ASTs. Missing dependencies are SKIPPED, never passed.
"""
from __future__ import annotations

import argparse
import csv
import statistics
from collections import defaultdict
from pathlib import Path

from engines.ast_engine import analyze, compare_analyses

ROOT = Path(__file__).resolve().parent / "expanded"


def _load_manifest(path: Path):
    with path.open("r", newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def run(dataset: Path = ROOT):
    manifest = _load_manifest(dataset / "manifest.csv")
    rows = []
    for item in manifest:
        language = item["language"]
        left_path = dataset / item["left_file"]
        right_path = dataset / item["right_file"]
        if not left_path.is_file() or not right_path.is_file():
            rows.append({**item, "status": "ERROR", "detail": "Pair source file missing."})
            continue

        try:
            left_src = left_path.read_text(encoding="utf-8")
            right_src = right_path.read_text(encoding="utf-8")
            left = analyze(left_src, language)
            right = analyze(right_src, language)
            comparison = compare_analyses(left, right)
        except Exception as exc:  # Keep one bad fixture from aborting the whole run.
            rows.append({**item, "status": "ERROR", "detail": f"{type(exc).__name__}: {exc}"})
            continue

        if not comparison.get("comparable"):
            detail = " | ".join(
                f"{side}: {result.get('parse_status')} ({result.get('parse_error') or 'no AST'})"
                for side, result in (("left", left), ("right", right))
                if result.get("ast_available") is not True
            ) or comparison.get("reason", "AST comparison unavailable")
            rows.append({
                **item, "status": "SKIPPED", "left_parser": left.get("parse_status"),
                "right_parser": right.get("parse_status"), "detail": detail,
            })
            continue

        rows.append({
            **item, "status": "PASS", "left_parser": left.get("parse_status"),
            "right_parser": right.get("parse_status"),
            "v1": comparison["similarity_v1"],
            "v2": comparison["similarity_v2"],
            "v3": comparison["similarity_v3"],
            "v3_logic": comparison["components_v3"]["logic_patterns"],
            "comment_invariant": (
                abs(comparison["similarity_v1"] - 100.0) < 0.05
                and abs(comparison["similarity_v2"] - 100.0) < 0.05
                and abs(comparison["similarity_v3"] - 100.0) < 0.05
            ) if item["category"] == "comment_invariance" else None,
        })
    return rows


def _mean(rows, key):
    values = [row[key] for row in rows if row.get("status") == "PASS" and isinstance(row.get(key), (int, float))]
    return statistics.mean(values) if values else None


def _fmt(value):
    return "—" if value is None else f"{value:.1f}%"


def render(rows) -> str:
    completed = [row for row in rows if row.get("status") == "PASS"]
    skipped = [row for row in rows if row.get("status") == "SKIPPED"]
    errors = [row for row in rows if row.get("status") == "ERROR"]
    lines = [
        "# CodeAuditor expanded similarity benchmark",
        "",
        "**Purpose:** regression and diagnostic evaluation of V1, V2 and V3 on labelled synthetic code pairs.",
        "**Important:** similarity scores are not probabilities of plagiarism and do not establish misconduct.",
        "",
        f"- Manifest pairs: **{len(rows)}**",
        f"- AST comparisons completed: **{len(completed)}**",
        f"- Skipped (parser unavailable/invalid AST): **{len(skipped)}**",
        f"- Fixture/runner errors: **{len(errors)}**",
        "",
        "## Pair-level results",
        "",
        "| Case | Language | Category | Relation | Status | V1 | V2 | V3 | V3 logic | Details |",
        "|---|---|---|---|---|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        vals = [_fmt(row.get(k)) for k in ("v1", "v2", "v3", "v3_logic")]
        details = row.get("detail", "") or row.get("notes", "")
        details = details.replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| {row.get('case_id')} | {row.get('language')} | {row.get('category')} | "
            f"{row.get('relation')} | {row.get('status')} | {vals[0]} | {vals[1]} | {vals[2]} | {vals[3]} | {details} |"
        )

    grouped = defaultdict(list)
    for row in rows:
        grouped[(row.get("category"), row.get("language"))].append(row)
    lines.extend(["", "## Category averages", "", "| Category | Language | Completed | V1 mean | V2 mean | V3 mean |", "|---|---|---:|---:|---:|---:|"])
    for (category, language), group_rows in sorted(grouped.items()):
        count = sum(row.get("status") == "PASS" for row in group_rows)
        lines.append(
            f"| {category} | {language} | {count}/{len(group_rows)} | "
            f"{_fmt(_mean(group_rows, 'v1'))} | {_fmt(_mean(group_rows, 'v2'))} | {_fmt(_mean(group_rows, 'v3'))} |"
        )

    lines.extend(["", "## Relation-family diagnostic", "", "Same-task alternate implementations are **ambiguous controls**, not positive plagiarism pairs: two students can solve the same assignment independently. Partial shared code is also ambiguous because overlap may be explained by common helpers or starter code. The more direct positive controls are copied/transformed code; negative controls are unrelated or near-miss programs.", "", "| Language | Copy-like transformations V3 mean | Negative controls V3 mean | Margin (copy-like − negative) | Same-task alternate V3 mean | Partial-overlap V3 mean |", "|---|---:|---:|---:|---:|---:|"])
    for language in ("Python", "JavaScript", "C"):
        copy_like = [r for r in rows if r.get("language") == language and r.get("relation") == "copy_like_transformation"]
        negative = [r for r in rows if r.get("language") == language and r.get("relation") == "negative_control"]
        same = [r for r in rows if r.get("language") == language and r.get("relation") == "ambiguous_same_task_control"]
        partial = [r for r in rows if r.get("language") == language and r.get("relation") == "ambiguous_partial_overlap"]
        copy_mean, negative_mean = _mean(copy_like, "v3"), _mean(negative, "v3")
        margin = copy_mean - negative_mean if copy_mean is not None and negative_mean is not None else None
        lines.append(f"| {language} | {_fmt(copy_mean)} | {_fmt(negative_mean)} | {_fmt(margin)} | {_fmt(_mean(same, 'v3'))} | {_fmt(_mean(partial, 'v3'))} |")

    comment_rows = [r for r in rows if r.get("category") == "comment_invariance"]
    comment_pass = sum(r.get("status") == "PASS" and r.get("comment_invariant") is True for r in comment_rows)
    comment_done = sum(r.get("status") == "PASS" for r in comment_rows)
    lines.extend(["", "## Invariance checks", "", f"- Comment-only invariance: **{comment_pass}/{comment_done}** completed pairs scored 100.0% on V1, V2 and V3."])
    lines.append("- Renaming, formatting, reordered declarations and equivalent update syntax are reported as measured pairs; they are not forced to meet a preselected score threshold.")

    lines.extend(["", "## Skips and errors", ""])
    if skipped:
        for row in skipped:
            lines.append(f"- **SKIPPED** {row.get('case_id')} / {row.get('language')}: {row.get('detail')}")
    else:
        lines.append("- None.")
    if errors:
        for row in errors:
            lines.append(f"- **ERROR** {row.get('case_id')} / {row.get('language')}: {row.get('detail')}")
    else:
        lines.append("- No fixture or runner errors.")

    lines.extend([
        "", "## Interpretation and limitations", "",
        "- This is a deterministic, hand-authored synthetic regression set, not a representative corpus of student submissions.",
        "- Multiple pairs per category improve coverage but do not replace held-out real-world data or human-labelled plagiarism cases.",
        "- Pair scores depend on parser versions and AST representations. A skipped pair is not evidence of successful parsing.",
        "- Same-task alternate implementations are not expected to score higher by definition; this is an ambiguity control, not a plagiarism-positive class.",
        "- V1 remains the stable default. V3 remains experimental until copy-like and negative-control behaviour is consistently stronger across broader, independently authored datasets and all supported languages.",
        "- Faculty review is required; no similarity percentage should automatically determine misconduct.",
    ])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "results.md")
    args = parser.parse_args()
    rows = run(args.dataset)
    report = render(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(report)
    print(f"Saved: {args.output.resolve()}")
    if any(row.get("status") == "ERROR" for row in rows):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
