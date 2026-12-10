"""Run the labelled Test-7 regression benchmark against V1/V2/V3.

Usage: python -m benchmarks.run_test7 [--output benchmarks/test7_results.md]
The script skips a pair when either parser cannot produce a valid AST.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from engines.ast_engine import analyze, compare_analyses

ROOT = Path(__file__).resolve().parent / "test7"
LANGUAGES = {"python": "Python", "javascript": "JavaScript", "c": "C"}


def run(dataset: Path = ROOT):
    rows = []
    for group in sorted(path for path in dataset.iterdir() if path.is_dir()):
        for language_dir in sorted(path for path in group.iterdir() if path.is_dir()):
            language = LANGUAGES.get(language_dir.name.lower())
            if not language:
                continue
            files = sorted(path for path in language_dir.iterdir() if path.suffix.lower() in {".py", ".js", ".c"})
            if len(files) != 2:
                rows.append({"group": group.name, "language": language, "status": "SKIPPED", "detail": f"Expected 2 files, found {len(files)}"})
                continue
            analyses = [analyze(file.read_text(encoding="utf-8"), language) for file in files]
            comparison = compare_analyses(*analyses)
            if not comparison.get("comparable"):
                parser_status = "; ".join(item.get("parse_status", "unknown") for item in analyses)
                errors = "; ".join(item.get("parse_error") or "" for item in analyses).strip("; ")
                rows.append({
                    "group": group.name, "language": language, "status": "SKIPPED",
                    "detail": f"{parser_status}. {errors}".strip(),
                    "pair": f"{files[0].name} ↔ {files[1].name}",
                })
                continue
            rows.append({
                "group": group.name, "language": language, "status": "PASS",
                "pair": f"{files[0].name} ↔ {files[1].name}",
                "v1": comparison["similarity_v1"], "v2": comparison["similarity_v2"],
                "v3": comparison["similarity_v3"],
                "v3_logic": comparison["components_v3"]["logic_patterns"],
            })
    return rows


def render(rows) -> str:
    lines = [
        "# CodeAuditor Test-7 benchmark results",
        "",
        "Scores are experimental similarity signals, not proof of plagiarism or AI authorship.",
        "V1 remains the dashboard default; V2 and V3 are evaluation candidates only.",
        "",
        "| Group | Language | Pair | Status | V1 | V2 | V3 | V3 logic | Detail |",
        "|---|---|---|---|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        values = [row.get("v1", "—"), row.get("v2", "—"), row.get("v3", "—"), row.get("v3_logic", "—")]
        values = [f"{value}%" if isinstance(value, (int, float)) else value for value in values]
        lines.append(
            f"| {row.get('group','—')} | {row.get('language','—')} | {row.get('pair','—')} | "
            f"{row.get('status','—')} | {values[0]} | {values[1]} | {values[2]} | {values[3]} | "
            f"{row.get('detail','')} |"
        )
    completed = [row for row in rows if row.get("status") == "PASS"]
    skipped = [row for row in rows if row.get("status") == "SKIPPED"]
    lines.extend([
        "", f"Completed comparisons: **{len(completed)}** · Skipped comparisons: **{len(skipped)}**", "",
        "## Interpretation", "",
        "- V1/V2 are retained unchanged for historical comparison.",
        "- V3 uses predicate, iteration and update patterns plus AST shape, operation/API, token and sequence features.",
        "- The benchmark is small and synthetic. Do not set disciplinary thresholds from these results.",
        "- A skipped pair is not a parser pass; install the language parser dependency and rerun.",
    ])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=Path("benchmarks/test7_results.md"))
    args = parser.parse_args()
    rows = run(args.dataset)
    report = render(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(report)
    print(f"Saved: {args.output.resolve()}")


if __name__ == "__main__":
    main()
