import importlib.util
import csv
from collections import Counter
from pathlib import Path

import pytest

from benchmarks.run_fragment_v4 import evaluate, load_pairs
from analyzers.risk_engine import calculate_risk
from engines.ast_engine import analyze, compare_analyses, compare_fragments
from engines.fragment_v4 import compare_v4_features


def _fragment(source, language):
    result = analyze(source, language)
    assert result["ast_available"] is True
    assert result["fragments"]
    return result["fragments"][0]


@pytest.mark.parametrize("language,source", [
    ("Python", "def work(values):\n total=0\n for value in values:\n  if value > 0: total += abs(value)\n return total\n"),
    ("JavaScript", "function work(values) { let total = 0; for (const value of values) { if (value > 0) total += Math.abs(value); } return total; }"),
    ("C", "int work(int values[], int n) { int total=0; for(int i=0;i<n;i++) { if(values[i]>0) total += abs(values[i]); } return total; }"),
])
def test_adapters_expose_language_neutral_semantic_features(language, source):
    features = _fragment(source, language)["v4_features"]
    assert any(feature.startswith("OPERATOR:") for feature in features)
    assert any(feature.startswith("ACCUMULATOR_UPDATE:") for feature in features)
    assert any(feature.startswith("RETURN:") for feature in features)
    assert any(feature.startswith("DECL:PARAM_COUNT:") for feature in features)
    assert any(feature.startswith("BRANCH_PREDICATE:") for feature in features)
    assert any(feature.startswith("LOOP_") for feature in features)
    assert any(feature.startswith("CALL_CATEGORY:") for feature in features)


@pytest.mark.parametrize("language,source", [
    ("Python", "def choose(x):\n match x:\n  case 1: return 2\n  case _: return 3\n"),
    ("JavaScript", "function choose(x) { switch (x) { case 1: return 2; default: return 3; } }"),
    ("C", "int choose(int x) { switch (x) { case 1: return 2; default: return 3; } }"),
])
def test_switch_and_branch_features_are_exposed(language, source):
    if language == "JavaScript" and not importlib.util.find_spec("esprima"):
        pytest.skip("Esprima is not installed")
    fragment = _fragment(source, language)
    assert any(value.startswith("BRANCH_PREDICATE:") for value in fragment["v4_features"])
    assert any(value.startswith("BRANCH_ARM:") for value in fragment["v4_features"])


def test_c_declared_return_and_parameter_types_are_retained():
    fragment = _fragment("long *lookup(const char *key) { return 0; }", "C")
    assert "DECL:RETURN_TYPE:POINTER:long" in fragment["v4_features"]
    assert any(value.startswith("DECL:PARAM_TYPE:POINTER:") for value in fragment["v4_features"])


def test_call_categories_distinguish_direct_member_and_constructor_calls():
    direct = _fragment("def f(x):\n return len(x)\n", "Python")["v4_features"]
    member = _fragment("def f(x):\n return x.strip()\n", "Python")["v4_features"]
    assert "CALL_CATEGORY:DIRECT" in direct
    assert "CALL_CATEGORY:MEMBER" in member


@pytest.mark.parametrize("language,sources", [
    ("JavaScript", (
        "function f(x) { return transform(x); }",
        "function f(x) { return x.transform(); }",
        "function f(x) { return new Box(x); }",
    )),
    ("C", (
        "int f(int x) { return transform(x); }",
        "struct Box { int (*transform)(int); }; int f(struct Box *x) { return x->transform(1); }",
    )),
])
def test_adapter_call_categories(language, sources):
    if language == "JavaScript" and not importlib.util.find_spec("esprima"):
        pytest.skip("Esprima is not installed")
    features = [_fragment(source, language)["v4_features"] for source in sources]
    assert "CALL_CATEGORY:DIRECT" in features[0]
    assert "CALL_CATEGORY:MEMBER" in features[1]
    if language == "JavaScript":
        assert "CALL_CATEGORY:CONSTRUCTOR" in features[2]


@pytest.mark.parametrize("language,pair", [
    ("Python", (
        "def a(items):\n total=0\n for x in items: total += x\n return total\n",
        "def b(values):\n total=0\n for value in values: total = total + value\n return total\n",
    )),
    ("JavaScript", (
        "function a(items) { let total=0; for (const x of items) total += x; return total; }",
        "function b(values) { let total=0; for (const value of values) total = total + value; return total; }",
    )),
    ("C", (
        "int a(int xs[], int n) { int total=0; for(int i=0;i<n;i++) total += xs[i]; return total; }",
        "int b(int values[], int count) { int total=0; for(int i=0;i<count;i++) total = total + values[i]; return total; }",
    )),
])
def test_v4_normalizes_renaming_and_equivalent_update_syntax(language, pair):
    first, second = (_fragment(code, language) for code in pair)
    result = compare_v4_features(first["v4_features"], second["v4_features"])
    assert Counter(first["v4_features"]) == Counter(second["v4_features"])
    assert result["score"] is not None


@pytest.mark.parametrize("language", ["Python", "JavaScript", "C"])
def test_v4_separates_different_task_functions_with_similar_control_flow(language):
    if language == "Python":
        sources = (
            "def solve(xs):\n best=xs[0]\n for x in xs:\n  if x > best: best=x\n return best\n",
            "def solve(xs):\n count=0\n for x in xs:\n  if x % 2 == 0: count += 1\n return count\n",
        )
    elif language == "JavaScript":
        sources = (
            "function solve(xs) { let best=xs[0]; for(let i=0;i<xs.length;i++) { if(xs[i]>best) best=xs[i]; } return best; }",
            "function solve(xs) { let count=0; for(let i=0;i<xs.length;i++) { if(xs[i]%2===0) count++; } return count; }",
        )
    else:
        sources = (
            "int solve(int xs[], int n) { int best=xs[0]; for(int i=1;i<n;i++) { if(xs[i]>best) best=xs[i]; } return best; }",
            "int solve(int xs[], int n) { int count=0; for(int i=0;i<n;i++) { if(xs[i]%2==0) count++; } return count; }",
        )
    first, second = (_fragment(code, language) for code in sources)
    v1 = compare_analyses(first["analysis"], second["analysis"])["similarity_v1"]
    v4 = compare_v4_features(first["v4_features"], second["v4_features"])["score"]
    assert v4 < v1


@pytest.mark.parametrize("language", ["Python", "JavaScript", "C"])
def test_partial_overlap_identifies_shared_helper_separately(language):
    manifest = Path("benchmarks/fragment_v4/manifest.csv")
    pairs = load_pairs(manifest)
    helper = next(row for row in pairs if row["group_id"] == "08_partial_shared_helper" and row["language"] == language and row["left_fragment_index"] == 0 and row["right_fragment_index"] == 0)
    main = next(row for row in pairs if row["group_id"] == "08_partial_shared_helper" and row["language"] == language and row["left_fragment_index"] == 1 and row["right_fragment_index"] == 1)
    assert helper["label"] == 1
    assert main["label"] == 0
    assert helper["v4"] > main["v4"]


def test_small_fragments_produce_finite_scores_and_component_evidence():
    left = _fragment("def value():\n return 1\n", "Python")
    right = _fragment("def result():\n return 2\n", "Python")
    result = compare_v4_features(left["v4_features"], right["v4_features"])
    assert result["score"] is not None and 0 <= result["score"] <= 100
    assert result["feature_count_a"] > 0
    assert "returns" in result["components"]


def test_invalid_and_missing_optional_parsers_do_not_create_v4_evidence(monkeypatch):
    invalid = analyze("def broken(:", "Python")
    assert invalid["fragments"] == []
    if importlib.util.find_spec("esprima"):
        import sys
        monkeypatch.setitem(sys.modules, "esprima", None)
        unavailable = analyze("function f() {}", "JavaScript")
        assert unavailable["ast_available"] is False
        assert unavailable["fragments"] == []


def test_v4_extraction_failure_does_not_invalidate_whole_file_ast(monkeypatch):
    import parsers.adapters as adapters

    def fail(*_args, **_kwargs):
        raise RuntimeError("experimental feature failure")

    monkeypatch.setattr(adapters, "language_neutral_features", fail)
    result = analyze("def intact():\n    return 3\n", "Python")
    assert result["ast_available"] is True
    assert result["syntax_valid"] is True
    assert result["fragments"]
    assert result["fragments"][0]["v4_features"] == []
    if importlib.util.find_spec("pycparser"):
        import sys
        monkeypatch.setitem(sys.modules, "pycparser", None)
        unavailable = analyze("int f(void) { return 1; }", "C")
        assert unavailable["ast_available"] is False
        assert unavailable["fragments"] == []


def test_raw_v1_and_whole_file_results_remain_separate_from_v4():
    left = analyze("def sum_values(xs):\n return sum(xs)\n", "Python")
    right = analyze("def total(values):\n return sum(values)\n", "Python")
    before = compare_analyses(left, right)
    fragment = compare_fragments(
        {"id": "l", "name": "left.py", "language": "Python"},
        {"id": "r", "name": "right.py", "language": "Python"},
        left["fragments"], right["fragments"],
    )[0]
    assert fragment["similarity_v1"] == fragment["similarity_v1_raw"] == before["similarity_v1"]
    assert "similarity_v4" in fragment
    assert {key: compare_analyses(left, right)[key] for key in ("similarity", "similarity_v1", "similarity_v2", "similarity_v3")} == {
        key: before[key] for key in ("similarity", "similarity_v1", "similarity_v2", "similarity_v3")
    }
    assert calculate_risk({"max_similarity": before["similarity_v1"]}) == calculate_risk({
        "max_similarity": before["similarity_v1"], "fragment_similarity_v4": 100.0,
    })


def test_evaluation_keeps_case_groups_in_one_split_and_uses_same_pairs():
    pairs = load_pairs()
    split_by_group = {}
    for row in pairs:
        split_by_group.setdefault(row["group_id"], set()).add(row["split"])
    assert all(len(splits) == 1 for splits in split_by_group.values())
    assert {row["split"] for row in pairs} == {"train", "validation", "test"}
    summaries, curves = evaluate(pairs)
    assert len(summaries) == 6
    assert curves
    assert all(row["v1_raw"] is not None and row["v4"] is not None for row in pairs)
    assert all(row["source_group"] for row in pairs)
    for item in summaries:
        assert item["heldout"]["groups"] > 0


def test_source_lineage_cross_split_is_rejected(tmp_path):
    original = Path("benchmarks/fragment_v4/manifest.csv")
    rows = list(csv.DictReader(original.open(encoding="utf-8-sig", newline="")))
    for row in rows:
        for key in ("left_file", "right_file"):
            row[key] = str((original.parent / row[key]).resolve())
    rows[1]["lineage_id"] = rows[0]["lineage_id"]
    rows[1]["split"] = "train" if rows[0]["split"] != "train" else "test"
    manifest = tmp_path / "manifest.csv"
    with manifest.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="Source lineage .* crosses splits"):
        load_pairs(manifest)


def test_exact_source_variant_cross_split_is_rejected(tmp_path):
    original = Path("benchmarks/fragment_v4/manifest.csv")
    rows = list(csv.DictReader(original.open(encoding="utf-8-sig", newline="")))
    for row in rows:
        for key in ("left_file", "right_file"):
            row[key] = str((original.parent / row[key]).resolve())
    rows[1]["lineage_id"] = "unrelated_manual_label"
    rows[1]["split"] = "train"
    rows[1]["left_file"] = rows[0]["left_file"]
    manifest = tmp_path / "manifest.csv"
    with manifest.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="Exact source variant crosses splits"):
        load_pairs(manifest)


def test_precision_recall_curves_include_zero_recall_no_prediction_point():
    pairs = load_pairs()
    _, curves = evaluate(pairs)
    for language in ("Python", "JavaScript", "C"):
        v4 = [row for row in curves if row["language"] == language and row["method"] == "V4 experimental"]
        assert v4
        assert v4[0]["recall"] == 0
        assert v4[0]["precision"] == 1


def test_validation_threshold_does_not_depend_on_heldout_scores():
    pairs = load_pairs()
    summaries_before, _ = evaluate(pairs)
    changed = [dict(row) for row in pairs]
    for row in changed:
        if row["split"] == "test":
            row["v1_raw"] = -1000
            row["v4"] = -1000
    summaries_after, _ = evaluate(changed)
    assert [(row["language"], row["method"], row["threshold_validation"]) for row in summaries_before] == [
        (row["language"], row["method"], row["threshold_validation"]) for row in summaries_after
    ]
