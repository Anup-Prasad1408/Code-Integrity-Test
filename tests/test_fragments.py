import importlib.util

import pytest

from engines.ast_engine import analyze, compare_analyses, compare_fragments


def _compare_sources(source_a, source_b, language="Python"):
    first = analyze(source_a, language)
    second = analyze(source_b, language)
    return first, second, compare_fragments(
        {"id": "a", "name": "a.src", "language": language},
        {"id": "b", "name": "b.src", "language": language},
        first["fragments"], second["fragments"],
    )


def test_python_function_fragments_have_names_and_exact_lines():
    result = analyze("# header\ndef first():\n    return 1\n\ndef second():\n    return 2\n", "Python")
    assert [(f["name"], f["start_line"], f["end_line"]) for f in result["fragments"]] == [
        ("first", 2, 3), ("second", 5, 6),
    ]


def test_javascript_functions_and_methods_have_source_locations():
    if not importlib.util.find_spec("esprima"):
        pytest.skip("Esprima is not installed")
    result = analyze("function first(x) {\n return x + 1;\n}\nclass Box {\n  method(x) { return x + 1; }\n}\n", "JavaScript")
    fragments = {f["name"]: f for f in result["fragments"]}
    assert (fragments["first"]["start_line"], fragments["first"]["end_line"]) == (1, 3)
    assert (fragments["method"]["start_line"], fragments["method"]["end_line"]) == (5, 5)


def test_c_functions_have_source_locations():
    if not importlib.util.find_spec("pycparser"):
        pytest.skip("pycparser is not installed")
    result = analyze("int first(int x) {\n  return x + 1;\n}\n\nint second(void) { return 2; }\n", "C")
    assert [(f["name"], f["start_line"], f["end_line"]) for f in result["fragments"]] == [
        ("first", 1, 3), ("second", 5, 5),
    ]
    assert result["fragments"][0]["analysis"]["normalized_tokens"][0] == "int"


def test_c_multiline_signature_starts_at_declaration_line():
    result = analyze("#include <stddef.h>\n\nint\nfirst(void)\n{\n  return 1;\n}\n", "C")
    assert result["fragments"][0]["name"] == "first"
    assert result["fragments"][0]["start_line"] == 3
    assert result["fragments"][0]["end_line"] == 7


def test_python_nested_function_is_its_own_fragment_and_not_in_parent_v4_events():
    result = analyze(
        "def outer(x):\n    def helper(y):\n        return y * 2\n    return helper(x)\n",
        "Python",
    )
    fragments = {fragment["name"]: fragment for fragment in result["fragments"]}
    assert set(fragments) == {"outer", "helper"}
    assert (fragments["outer"]["start_line"], fragments["outer"]["end_line"]) == (1, 4)
    assert (fragments["helper"]["start_line"], fragments["helper"]["end_line"]) == (2, 3)
    assert "OPERATOR:*" not in fragments["outer"]["v4_features"]
    assert "OPERATOR:*" in fragments["helper"]["v4_features"]


def test_python_method_fragment_preserves_method_lines():
    result = analyze("class Worker:\n    def run(self, value):\n        return value + 1\n", "Python")
    method = next(fragment for fragment in result["fragments"] if fragment["name"] == "run")
    assert (method["start_line"], method["end_line"]) == (2, 3)


def test_javascript_nested_arrow_is_a_fragment_and_parent_v4_skips_its_events():
    if not importlib.util.find_spec("esprima"):
        pytest.skip("Esprima is not installed")
    result = analyze(
        "function outer(x) {\n const helper = (y) => y * 2;\n return helper(x);\n}\n",
        "JavaScript",
    )
    fragments = {fragment["name"]: fragment for fragment in result["fragments"]}
    assert set(fragments) == {"outer", "helper"}
    assert (fragments["outer"]["start_line"], fragments["outer"]["end_line"]) == (1, 4)
    assert (fragments["helper"]["start_line"], fragments["helper"]["end_line"]) == (2, 2)
    assert "OPERATOR:*" not in fragments["outer"]["v4_features"]
    assert "OPERATOR:*" in fragments["helper"]["v4_features"]


def test_renamed_functions_with_same_structure_match_using_existing_v1():
    _, _, matches = _compare_sources(
        "def total(values):\n    result = 0\n    for value in values:\n        result += value\n    return result\n",
        "def accumulate(items):\n    count = 0\n    for item in items:\n        count += item\n    return count\n",
    )
    assert len(matches) == 1
    assert matches[0]["fragment_a"]["name"] == "total"
    assert matches[0]["fragment_b"]["name"] == "accumulate"
    assert matches[0]["similarity"] == matches[0]["similarity_v1"] == 100.0


def test_unrelated_and_partially_overlapping_functions_are_reported_per_fragment():
    _, _, matches = _compare_sources(
        "def copied(xs):\n    return [x for x in xs if x > 0]\n\ndef unrelated(xs):\n    return max(xs)\n",
        "def renamed(items):\n    return [item for item in items if item > 0]\n\ndef other(text):\n    return text.upper()\n",
    )
    assert len(matches) == 4
    scores = {(m["fragment_a"]["name"], m["fragment_b"]["name"]): m["similarity_v1"] for m in matches}
    assert scores[("copied", "renamed")] > scores[("unrelated", "other")]
    assert len({(m["fragment_a"]["start_line"], m["fragment_b"]["start_line"]) for m in matches}) == len(matches)


def test_invalid_and_unsupported_sources_do_not_produce_ast_fragments():
    invalid = analyze("def broken(:\n pass", "Python")
    unsupported = analyze("int f() {}", "Java")
    assert invalid["ast_available"] is False
    assert invalid["fragments"] == []
    assert unsupported["ast_available"] is False
    assert unsupported["fragments"] == []
    assert compare_fragments({"id": "a", "language": "Python"}, {"id": "b", "language": "Java"}, [], []) == []


def test_invalid_javascript_and_c_parses_do_not_emit_fragments():
    if importlib.util.find_spec("esprima"):
        javascript = analyze("function broken( {", "JavaScript")
        assert javascript["ast_available"] is False
        assert javascript["fragments"] == []
    if importlib.util.find_spec("pycparser"):
        c_result = analyze("int broken( {", "C")
        assert c_result["ast_available"] is False
        assert c_result["fragments"] == []


def test_whole_file_v1_v2_v3_scores_and_fields_are_unchanged():
    first = analyze("def calc_sum(arr):\n total=0\n for x in arr:\n  total += x\n return total\n", "Python")
    second = analyze("def compute(items):\n s=0\n for el in items:\n  s += el\n return s\n", "Python")
    result = compare_analyses(first, second)
    assert (result["similarity"], result["similarity_v1"], result["similarity_v2"], result["similarity_v3"]) == (100.0, 100.0, 100.0, 100.0)
    assert result["scoring_version_default"] == "v1"

