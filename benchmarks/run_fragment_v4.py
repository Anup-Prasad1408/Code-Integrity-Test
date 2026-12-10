"""Evaluate raw V1 and experimental V4 on grouped labeled function pairs."""
from __future__ import annotations

import argparse
import csv
import json
import math
import hashlib
from pathlib import Path

from engines.ast_engine import analyze, compare_analyses
from engines.fragment_v4 import compare_v4_features

ROOT = Path(__file__).resolve().parent / "fragment_v4"
def _positive_pairs(value: str) -> set[tuple[int, int]]:
    if not value.strip():
        return set()
    return {tuple(map(int, pair.split(":"))) for pair in value.split(";")}


def load_pairs(manifest: Path = ROOT / "manifest.csv") -> list[dict]:
    base = manifest.parent
    cache = {}
    pairs = []
    with manifest.open("r", newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    group_splits = {}
    source_splits = {}
    for row in rows:
        group = row["case_id"]
        split = row["split"]
        lineage = row.get("lineage_id", "").strip()
        if not lineage:
            raise ValueError(f"Missing source-lineage grouping for {group}.")
        if lineage in group_splits and group_splits[lineage] != split:
            raise ValueError(f"Source lineage {lineage} crosses splits.")
        group_splits[lineage] = split
        if split not in {"train", "validation", "test"}:
            raise ValueError(f"Unsupported split {split!r} for {group}.")
        language = row["language"]
        positive = _positive_pairs(row["positive_index_pairs"])
        sides = []
        for side in ("left_file", "right_file"):
            path = (base / row[side]).resolve()
            key = (path, language)
            if key not in cache:
                source = path.read_text(encoding="utf-8")
                digest = hashlib.sha256(source.encode("utf-8")).hexdigest()
                if digest in source_splits and source_splits[digest] != split:
                    raise ValueError(f"Exact source variant crosses splits: {path}")
                source_splits[digest] = split
                result = analyze(source, language)
                if result.get("ast_available") is not True:
                    raise ValueError(f"Invalid AST in {path}: {result.get('parse_error')}")
                cache[key] = result["fragments"]
            sides.append((path, cache[key]))
        left_path, left_fragments = sides[0]
        right_path, right_fragments = sides[1]
        if not left_fragments or not right_fragments:
            raise ValueError(f"No function fragments in pair group {group}, {language}.")
        if any(i >= len(left_fragments) or j >= len(right_fragments) for i, j in positive):
            raise ValueError(f"Positive fragment index is out of range in {group}, {language}.")
        for i, left in enumerate(left_fragments):
            for j, right in enumerate(right_fragments):
                whole = compare_analyses(left["analysis"], right["analysis"])
                v4 = compare_v4_features(left.get("v4_features", []), right.get("v4_features", []))
                pairs.append({
                    "pair_id": f"{group}:{language}:{i}-{j}", "group_id": group,
                    "source_group": lineage,
                    "split": split, "category": row["category"], "relation": row["relation"],
                    "language": language, "left_file": str(left_path), "right_file": str(right_path),
                    "left_fragment_index": i, "right_fragment_index": j,
                    "left_fragment_name": left["name"], "right_fragment_name": right["name"],
                    "left_start_line": left["start_line"], "left_end_line": left["end_line"],
                    "right_start_line": right["start_line"], "right_end_line": right["end_line"],
                    "label": int((i, j) in positive),
                    "v1_raw": whole["similarity_v1"], "v1_components": whole["components_v1"],
                    "v4": v4["score"], "v4_components": v4["components"],
                    "v4_evidence": {key: v4[key] for key in (
                        "feature_count_a", "feature_count_b", "shared_feature_count",
                    )},
                })
    return pairs


def _metrics(rows: list[dict], score_key: str, threshold: float) -> dict:
    valid = [row for row in rows if row.get(score_key) is not None]
    tp = sum(row["label"] == 1 and row[score_key] >= threshold for row in valid)
    fp = sum(row["label"] == 0 and row[score_key] >= threshold for row in valid)
    fn = sum(row["label"] == 1 and row[score_key] < threshold for row in valid)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": precision, "recall": recall, "f1": f1,
        "tp": tp, "fp": fp, "fn": fn, "n": len(valid),
        "groups": len({row.get("source_group") for row in valid if row.get("source_group")}),
    }


def _select_threshold(rows: list[dict], score_key: str) -> tuple[float, dict]:
    values = sorted({float(row[score_key]) for row in rows if row.get(score_key) is not None})
    if not values:
        raise ValueError(f"No validation scores for {score_key}.")
    candidates = values + [math.nextafter(values[-1], math.inf)]
    scored = [(threshold, _metrics(rows, score_key, threshold)) for threshold in candidates]
    # The threshold maximizes validation F1; ties prefer precision, then the stricter threshold.
    return max(scored, key=lambda item: (item[1]["f1"], item[1]["precision"], item[0]))


def evaluate(pairs: list[dict]) -> tuple[list[dict], list[dict]]:
    heldout = [row for row in pairs if row["split"] == "test"]
    validation = [row for row in pairs if row["split"] == "validation"]
    summaries, curves = [], []
    for language in ("Python", "JavaScript", "C"):
        valid_rows = [row for row in validation if row["language"] == language]
        test_rows = [row for row in heldout if row["language"] == language]
        for method, score_key in (("V1 raw", "v1_raw"), ("V4 experimental", "v4")):
            threshold, val_metrics = _select_threshold(valid_rows, score_key)
            test_metrics = _metrics(test_rows, score_key, threshold)
            summaries.append({
                "language": language, "method": method, "threshold_validation": threshold,
                "validation": val_metrics, "heldout": test_metrics,
            })
            unique = sorted({float(row[score_key]) for row in test_rows if row.get(score_key) is not None}, reverse=True)
            if unique:
                # Conventional PR origin: threshold above every score predicts no positives.
                unique.insert(0, math.nextafter(unique[0], math.inf))
            for value in unique:
                metrics = _metrics(test_rows, score_key, value)
                no_predictions = bool(test_rows) and value > max(
                    float(row[score_key]) for row in test_rows if row.get(score_key) is not None
                )
                curves.append({
                    "language": language, "method": method, "threshold": value,
                    "precision": 1.0 if no_predictions else metrics["precision"], "recall": metrics["recall"],
                    "f1": metrics["f1"], "n": metrics["n"],
                })
    return summaries, curves


def render_report(pairs: list[dict], summaries: list[dict]) -> str:
    lines = [
        "# Fragment similarity V1 / V4 evaluation", "",
        "V1 is the existing raw fragment score. V4 is an experimental language-neutral semantic-event overlap score.",
        "All pairs are generated from the same fragment pairs. V4 is not used for review priority or disciplinary decisions.",
        "Related variants are assigned a shared source-lineage/algorithm-template group and never cross splits.", "",
        "V4 uses no fitted parameters; train groups are reserved for future development. Validation alone selects reporting thresholds.",
        f"- Labeled fragment pairs: **{len(pairs)}**",
        f"- Train pairs: **{sum(row['split'] == 'train' for row in pairs)}**",
        f"- Validation pairs: **{sum(row['split'] == 'validation' for row in pairs)}**",
        f"- Held-out test pairs: **{sum(row['split'] == 'test' for row in pairs)}**", "",
        "## Independent source groups", "",
        "| Split | Independent lineage groups | Fragment pairs |", "|---|---:|---:|",
    ]
    for split in ("train", "validation", "test"):
        split_rows = [row for row in pairs if row["split"] == split]
        lines.append(f"| {split} | {len({row['source_group'] for row in split_rows})} | {len(split_rows)} |")
    lines.extend([
        "", "## Held-out metrics (threshold selected on validation only)", "",
        "| Language | Method | Validation threshold | Test precision | Test recall | Test F1 | TP | FP | FN | Pairs | Groups |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for item in summaries:
        metric = item["heldout"]
        lines.append(
            f"| {item['language']} | {item['method']} | {item['threshold_validation']:.4f} | "
            f"{metric['precision']:.3f} | {metric['recall']:.3f} | {metric['f1']:.3f} | "
            f"{metric['tp']} | {metric['fp']} | {metric['fn']} | {metric['n']} | {metric['groups']} |"
        )
    lines.extend([
        "", "## Validation metrics", "", "| Language | Method | Precision | Recall | F1 | TP | FP | FN | Pairs | Groups |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for item in summaries:
        metric = item["validation"]
        lines.append(
            f"| {item['language']} | {item['method']} | {metric['precision']:.3f} | {metric['recall']:.3f} | "
            f"{metric['f1']:.3f} | {metric['tp']} | {metric['fp']} | {metric['fn']} | {metric['n']} | {metric['groups']} |"
        )
    lines.extend([
        "", "## Evaluation notes", "",
        "- Validation thresholds maximize F1; ties prefer higher precision and then the stricter threshold.",
        "- Per-pair scores and component evidence are retained in `per_pair_results.csv`.",
        "- Held-out precision-recall curve points are retained in `precision_recall.csv`.",
        "- The synthetic dataset is small and hand-labeled; metrics do not establish real-world accuracy.",
        "- V4 is an experimental candidate. No score is a finding of plagiarism or misconduct.",
    ])
    return "\n".join(lines) + "\n"


def _write_csv(path: Path, rows: list[dict]):
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0])
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value for key, value in row.items()})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=ROOT / "manifest.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT)
    args = parser.parse_args()
    pairs = load_pairs(args.manifest)
    summaries, curves = evaluate(pairs)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "results.md").write_text(render_report(pairs, summaries), encoding="utf-8")
    _write_csv(args.output_dir / "per_pair_results.csv", pairs)
    _write_csv(args.output_dir / "precision_recall.csv", curves)
    print(render_report(pairs, summaries))


if __name__ == "__main__":
    main()
