from __future__ import annotations

import hashlib
import io
import math
import re
import tokenize as py_tokenize
from collections import Counter
from difflib import SequenceMatcher
from engines.fragment_v4 import compare_v4_features

from parsers.source_utils import strip_c_comments, strip_js_comments


TOKEN_RE = re.compile(
    r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|'
    r'[A-Za-z_$][A-Za-z0-9_$]*|(?:\d+(?:\.\d+)?)|'
    r'===|!==|==|!=|<=|>=|=>|\+\+|--|\+=|-=|\*=|/=|&&|\|\||->|::|'
    r'[{}()\[\];,.?:~!%^&*+\-/=<>|]'
)

KEYWORDS = {
    "Python": set(
        "def class if elif else for while try except finally with as return "
        "yield raise import from pass break continue lambda async await "
        "True False None and or not in is global nonlocal match case".split()
    ),
    "JavaScript": set(
        "function class if else for while do switch case break continue return "
        "try catch finally throw new const let var import from export default "
        "async await yield this true false null undefined typeof instanceof "
        "in of".split()
    ),
    "C": set(
        "int char float double void long short signed unsigned const static "
        "struct typedef enum union if else for while do switch case break "
        "continue return sizeof include define NULL".split()
    ),
}

OPERATORS = {
    "==", "!=", "===", "!==", "<", ">", "<=", ">=", "+", "-", "*", "/", "%",
    "=", "+=", "-=", "*=", "/=", "&&", "||", "!", "&", "|", "^", "++", "--",
}


def _language_name(language: str) -> str:
    normalized = str(language).strip().casefold()
    names = {name.casefold(): name for name in KEYWORDS}
    return names.get(normalized, str(language).strip())


def remove_comments(source: str, language: str) -> str:
    """Remove comments without altering the caller's source string."""
    language = _language_name(language)
    if language == "Python":
        try:
            tokens = py_tokenize.generate_tokens(io.StringIO(source).readline)
            filtered = [tok for tok in tokens if tok.type != py_tokenize.COMMENT]
            return py_tokenize.untokenize(filtered)
        except (py_tokenize.TokenError, IndentationError, SyntaxError):
            # Preserve malformed source for the explicitly labelled lexical fallback.
            return source
    if language == "JavaScript":
        return strip_js_comments(source)
    if language == "C":
        return strip_c_comments(source)
    return source


def tokenize(source: str, language: str) -> list[str]:
    language = _language_name(language)
    source_without_comments = remove_comments(source, language)
    result = []
    for token in TOKEN_RE.findall(source_without_comments):
        if token.startswith(("'", '"', "`")):
            result.append("<STR>")
        elif token[0].isdigit():
            result.append("<NUM>")
        elif re.match(r"[A-Za-z_$]", token):
            result.append(token if token in KEYWORDS.get(language, set()) else "<ID>")
        else:
            result.append(token)
    return result


def language_ast_features(source: str, language: str):
    """Parse through the registered adapter and return legacy raw features."""
    from parsers.registry import registry
    import parsers.adapters  # noqa: F401 - register built-ins

    parsed = registry.parse(language, source)
    if parsed.syntax_valid is None:
        raise ImportError(parsed.error or f"{language} parser unavailable.")
    if not parsed.syntax_valid:
        raise ValueError(parsed.error or f"{language} parser failed.")
    return parsed.node_labels, parsed.edges


def python_features(source: str):
    """Backward-compatible wrapper around the registered Python adapter."""
    labels, edges = language_ast_features(source, "Python")
    from parsers.registry import registry
    import parsers.adapters  # noqa: F401
    parsed = registry.parse("Python", source)
    metrics = parsed.metrics or {}
    return (
        labels, edges, int(metrics.get("functions", 0)), int(metrics.get("classes", 0)),
        int(metrics.get("branches", 0)), int(metrics.get("loops", 0)),
    )


def make_ngrams(items: list[str], size: int) -> Counter:
    if len(items) < size:
        return Counter()
    return Counter(tuple(items[i:i + size]) for i in range(len(items) - size + 1))


def counter_similarity(a: Counter, b: Counter) -> float:
    """Multiset Jaccard similarity with multiplicity."""
    if not a or not b:
        return 0.0
    keys = set(a) | set(b)
    intersection = sum(min(a[k], b[k]) for k in keys)
    union = sum(max(a[k], b[k]) for k in keys)
    return intersection / union if union else 0.0


def weighted_counter_similarity(a: Counter, b: Counter) -> float:
    """Pair-adaptive weighted multiset Jaccard; experimental, not corpus IDF."""
    if not a or not b:
        return 0.0
    keys = set(a) | set(b)
    numerator = denominator = 0.0
    for key in keys:
        ca, cb = a.get(key, 0), b.get(key, 0)
        weight = 1.0 / (1.0 + math.log1p(max(ca, cb)))
        numerator += weight * min(ca, cb)
        denominator += weight * max(ca, cb)
    return numerator / denominator if denominator else 0.0


def distribution_similarity(a: Counter, b: Counter) -> float:
    """Compare relative feature frequencies."""
    if not a or not b:
        return 0.0
    total_a, total_b = sum(a.values()), sum(b.values())
    keys = set(a) | set(b)
    distance = sum(abs(a[k] / total_a - b[k] / total_b) for k in keys)
    return max(0.0, 1.0 - distance / 2.0)


def interpretation_for(score: float) -> str:
    if score >= 80:
        return "High structural overlap; manual review recommended."
    if score >= 60:
        return "Moderate structural overlap; inspect matching patterns."
    return "Lower structural overlap in this comparison."


def _lexical_metrics(tokens: list[str]) -> dict:
    return {
        "functions": sum(1 for i, token in enumerate(tokens[:-1]) if token == "<ID>" and tokens[i + 1] == "("),
        "classes": sum(1 for token in tokens if token == "class"),
        "branches": sum(1 for token in tokens if token in {"if", "switch", "case", "?"}),
        "loops": sum(1 for token in tokens if token in {"for", "while", "do"}),
    }


def _fragment_analysis(fragment: dict) -> dict:
    """Build the same feature representation used by the whole-file comparator."""
    language = fragment["language"]
    labels = fragment["node_labels"]
    normalized_labels = fragment["normalized_labels"]
    tokens = tokenize(fragment.get("source", ""), language)
    structural = make_ngrams(labels, 3)
    canonical = make_ngrams(normalized_labels, 3)
    token_ngrams = make_ngrams(tokens, 4)
    return {
        "language": language, "syntax_valid": True, "ast_available": True,
        "structure": labels, "normalized_structure": normalized_labels,
        "normalized_tokens": tokens,
        "structural_ngrams": {repr(k): v for k, v in structural.items()},
        "canonical_ngrams": {repr(k): v for k, v in canonical.items()},
        "edge_features": dict(Counter(fragment["edges"])),
        "role_edge_features": dict(Counter(fragment["role_edges"])),
        "token_ngrams": {repr(k): v for k, v in token_ngrams.items()},
        "operator_features": dict(Counter(token for token in tokens if token in OPERATORS)),
        "semantic_features": dict(Counter(fragment["semantic_features"])),
        "shape_features": dict(Counter(fragment["shape_features"])),
        "logic_features": dict(Counter(set(fragment["logic_features"]))),
        "structural_fingerprint": hashlib.sha256("|".join(labels).encode("utf-8")).hexdigest(),
    }


def analyze(source_code: str, language: str) -> dict:
    language = _language_name(language)
    result = {
        "language": language,
        "parse_status": "not parsed",
        "syntax_valid": None,
        "ast_available": False,
        "node_count": 0,
        "structural_fingerprint": "",
        "normalized_tokens": [],
        "functions": 0,
        "classes": 0,
        "branches": 0,
        "loops": 0,
        "structure": [],
        "normalized_structure": [],
        "parse_error": None,
        "structural_ngrams": {},
        "edge_features": {},
        "token_ngrams": {},
        "operator_features": {},
        "canonical_ngrams": {},
        "role_edge_features": {},
        "semantic_features": {},
        "shape_features": {},
        "logic_features": {},
        "fragments": [],
    }

    if not isinstance(source_code, str) or not source_code.strip():
        result.update(syntax_valid=False, parse_status="empty", parse_error="No source code provided.")
        return result

    from parsers.registry import registry
    import parsers.adapters  # noqa: F401 - registration is idempotent through import caching

    parsed = registry.parse(language, source_code)
    result["syntax_valid"] = parsed.syntax_valid
    result["parse_error"] = parsed.error
    labels = []
    edges = []
    normalized_labels = []
    role_edges = []
    semantic = []
    shapes = []
    logic = []

    if parsed.syntax_valid is True:
        labels = parsed.node_labels
        edges = parsed.edges
        normalized_labels = parsed.normalized_labels
        role_edges = parsed.role_edges
        semantic = parsed.semantic_features
        shapes = parsed.shape_features
        logic = parsed.logic_features
        result["parse_status"] = parsed.parser_name
        result["ast_available"] = True
        counts = parsed.metrics or {}
        result["functions"] = int(counts.get("functions", 0))
        result["classes"] = int(counts.get("classes", 0))
        result["branches"] = int(counts.get("branches", 0))
        result["loops"] = int(counts.get("loops", 0))
        for fragment in parsed.fragments:
            try:
                result["fragments"].append(
                    {key: fragment[key] for key in ("name", "language", "start_line", "end_line")}
                    | {"analysis": _fragment_analysis(fragment), "v4_features": fragment.get("v4_features", [])}
                )
            except Exception:
                # A fragment-only feature issue cannot invalidate whole-file AST evidence.
                continue
    else:
        fallback_tokens = tokenize(source_code, language)
        labels = fallback_tokens
        normalized_labels = []
        role_edges = []
        semantic = []
        shapes = []
        logic = []
        result.update(_lexical_metrics(fallback_tokens))
        if parsed.syntax_valid is None:
            result["parse_status"] = "token fallback (parser unavailable)"
        else:
            result["parse_status"] = "syntax error · lexical fallback"

    try:
        normalized = tokenize(source_code, language)
    except Exception as exc:
        normalized = TOKEN_RE.findall(source_code)
        result["syntax_valid"] = False
        result["parse_error"] = result.get("parse_error") or f"Tokenizer fallback: {type(exc).__name__}: {exc}"
        result["parse_status"] = "tokenizer error · lexical fallback"
        result["ast_available"] = False

    result["normalized_tokens"] = normalized[:20000]
    result["structure"] = labels[:5000]
    result["normalized_structure"] = normalized_labels[:5000]
    result["node_count"] = len(labels)

    if result["ast_available"]:
        structural_ngrams = make_ngrams(labels, 3)
        canonical_ngrams = make_ngrams(normalized_labels, 3)
        token_ngrams = make_ngrams(normalized, 4)
        edge_features = Counter(edges)
        role_edge_features = Counter(role_edges)
        operator_features = Counter(token for token in normalized if token in OPERATORS)
        semantic_features = Counter(semantic)
        shape_features = Counter(shapes)
        logic_features_counter = Counter(set(logic))

        result["structural_ngrams"] = {repr(k): v for k, v in structural_ngrams.items()}
        result["canonical_ngrams"] = {repr(k): v for k, v in canonical_ngrams.items()}
        result["edge_features"] = dict(edge_features)
        result["role_edge_features"] = dict(role_edge_features)
        result["token_ngrams"] = {repr(k): v for k, v in token_ngrams.items()}
        result["operator_features"] = dict(operator_features)
        result["semantic_features"] = dict(semantic_features)
        result["shape_features"] = dict(shape_features)
        result["logic_features"] = dict(logic_features_counter)
        fingerprint_source = "|".join(labels)
        result["structural_fingerprint"] = hashlib.sha256(fingerprint_source.encode("utf-8")).hexdigest()
    else:
        result["node_count"] = 0
        # Token fallback remains useful for display/debugging, but is never
        # misrepresented as AST evidence or fed into pairwise AST scoring.
        result["structure"] = []

    return result


def compare_analyses(a: dict, b: dict) -> dict:
    if str(a.get("language", "")).strip().casefold() != str(b.get("language", "")).strip().casefold():
        return {
            "comparable": False, "similarity": None, "similarity_v1": None,
            "similarity_v2": None, "similarity_v3": None,
            "reason": "Different programming languages.",
        }

    if a.get("ast_available") is not True or b.get("ast_available") is not True:
        return {
            "comparable": False, "similarity": None, "similarity_v1": None,
            "similarity_v2": None, "similarity_v3": None,
            "reason": "AST comparison unavailable: one or both submissions did not produce a valid AST.",
        }

    seq_a, seq_b = a.get("structure", []), b.get("structure", [])
    tok_a, tok_b = a.get("normalized_tokens", []), b.get("normalized_tokens", [])
    norm_a = a.get("normalized_structure", [])
    norm_b = b.get("normalized_structure", [])
    if not seq_a or not seq_b or not tok_a or not tok_b:
        return {
            "comparable": False, "similarity": None, "similarity_v1": None,
            "similarity_v2": None, "similarity_v3": None,
            "reason": "One submission has no comparable AST structure.",
        }

    structural_a, structural_b = Counter(a.get("structural_ngrams", {})), Counter(b.get("structural_ngrams", {}))
    edges_a, edges_b = Counter(a.get("edge_features", {})), Counter(b.get("edge_features", {}))
    tokens_a, tokens_b = Counter(a.get("token_ngrams", {})), Counter(b.get("token_ngrams", {}))
    operators_a, operators_b = Counter(a.get("operator_features", {})), Counter(b.get("operator_features", {}))

    structure_score = counter_similarity(structural_a, structural_b)
    edge_score = counter_similarity(edges_a, edges_b)
    token_score = counter_similarity(tokens_a, tokens_b)
    operator_score = distribution_similarity(operators_a, operators_b)
    sequence_score = SequenceMatcher(None, seq_a, seq_b, autojunk=False).ratio()

    # V1 and V2 are retained verbatim as historical baselines.
    score_v1 = (
        0.30 * structure_score + 0.30 * edge_score + 0.20 * token_score
        + 0.10 * operator_score + 0.10 * sequence_score
    ) * 100

    structure_v2 = weighted_counter_similarity(structural_a, structural_b)
    edge_v2 = weighted_counter_similarity(edges_a, edges_b)
    token_v2 = weighted_counter_similarity(tokens_a, tokens_b)
    score_v2 = (
        0.30 * structure_v2 + 0.25 * edge_v2 + 0.30 * token_v2
        + 0.05 * operator_score + 0.10 * sequence_score
    ) * 100

    # V3 adds field/role-aware AST edges and value-free operation/API features.
    # It is experimental and is not the default review score until a larger,
    # labelled benchmark supports that choice.
    canonical_a, canonical_b = Counter(a.get("canonical_ngrams", {})), Counter(b.get("canonical_ngrams", {}))
    role_a, role_b = Counter(a.get("role_edge_features", {})), Counter(b.get("role_edge_features", {}))
    semantic_a, semantic_b = Counter(a.get("semantic_features", {})), Counter(b.get("semantic_features", {}))
    shapes_a, shapes_b = Counter(a.get("shape_features", {})), Counter(b.get("shape_features", {}))
    logic_a, logic_b = Counter(a.get("logic_features", {})), Counter(b.get("logic_features", {}))
    canonical_score = counter_similarity(canonical_a, canonical_b)
    role_score = counter_similarity(role_a, role_b)
    semantic_score = counter_similarity(semantic_a, semantic_b)
    normalized_sequence_score = SequenceMatcher(None, norm_a, norm_b, autojunk=False).ratio()
    shape_score = counter_similarity(shapes_a, shapes_b)
    logic_score = counter_similarity(logic_a, logic_b)
    score_v3 = (
        0.60 * logic_score + 0.10 * shape_score + 0.05 * canonical_score
        + 0.05 * role_score + 0.10 * semantic_score + 0.05 * token_score
        + 0.05 * normalized_sequence_score
    ) * 100

    components_v1 = {
        "structure": round(structure_score * 100, 1), "edges": round(edge_score * 100, 1),
        "tokens": round(token_score * 100, 1), "operators": round(operator_score * 100, 1),
        "sequence": round(sequence_score * 100, 1),
    }
    components_v2 = {
        "structure": round(structure_v2 * 100, 1), "edges": round(edge_v2 * 100, 1),
        "tokens": round(token_v2 * 100, 1), "operators": round(operator_score * 100, 1),
        "sequence": round(sequence_score * 100, 1),
    }
    components_v3 = {
        "normalized_structure": round(canonical_score * 100, 1),
        "local_ast_shapes": round(shape_score * 100, 1),
        "logic_patterns": round(logic_score * 100, 1),
        "role_edges": round(role_score * 100, 1),
        "operations_and_apis": round(semantic_score * 100, 1),
        "tokens": round(token_score * 100, 1),
        "normalized_sequence": round(normalized_sequence_score * 100, 1),
    }

    exact = a.get("structural_fingerprint") == b.get("structural_fingerprint")
    return {
        "comparable": True,
        "similarity": round(score_v1, 1),
        "similarity_v1": round(score_v1, 1),
        "similarity_v2": round(score_v2, 1),
        "similarity_v3": round(score_v3, 1),
        "structure_similarity": round(structure_score * 100, 1),
        "edge_similarity": round(edge_score * 100, 1),
        "normalized_token_similarity": round(token_score * 100, 1),
        "operator_similarity": round(operator_score * 100, 1),
        "sequence_similarity": round(sequence_score * 100, 1),
        "components_v1": components_v1,
        "components_v2": components_v2,
        "components_v3": components_v3,
        "interpretation": interpretation_for(score_v1),
        "interpretation_v1": interpretation_for(score_v1),
        "interpretation_v2": interpretation_for(score_v2),
        "interpretation_v3": interpretation_for(score_v3),
        "exact_structural_fingerprint": exact,
        "scoring_version_default": "v1",
        "v2_note": "Experimental pair-adaptive weighting; not corpus-trained IDF or validated for plagiarism decisions.",
        "v3_note": "Experimental role-aware and operation-aware score; not calibrated or validated for plagiarism decisions.",
    }


def compare_fragments(file_a: dict, file_b: dict, fragments_a: list[dict], fragments_b: list[dict]) -> list[dict]:
    """Compare unique, same-language fragment pairs with the existing score formula."""
    if str(file_a.get("language", "")).casefold() != str(file_b.get("language", "")).casefold():
        return []
    rows, seen = [], set()
    for fragment_a in fragments_a:
        for fragment_b in fragments_b:
            if fragment_a.get("language", "").casefold() != fragment_b.get("language", "").casefold():
                continue
            location_a = (file_a.get("id"), fragment_a.get("start_line"), fragment_a.get("end_line"), fragment_a.get("name"))
            location_b = (file_b.get("id"), fragment_b.get("start_line"), fragment_b.get("end_line"), fragment_b.get("name"))
            key = tuple(sorted((location_a, location_b), key=repr))
            if key in seen:
                continue
            seen.add(key)
            comparison = compare_analyses(fragment_a["analysis"], fragment_b["analysis"])
            if not comparison.get("comparable"):
                continue
            v4 = compare_v4_features(fragment_a.get("v4_features", []), fragment_b.get("v4_features", []))
            rows.append({
                "file_a": file_a.get("name", ""), "file_b": file_b.get("name", ""),
                "file_a_id": file_a.get("id"), "file_b_id": file_b.get("id"),
                "fragment_a": {key: fragment_a.get(key) for key in ("name", "language", "start_line", "end_line")},
                "fragment_b": {key: fragment_b.get(key) for key in ("name", "language", "start_line", "end_line")},
                "similarity_v1_raw": comparison["similarity_v1"],
                "similarity_v4": v4["score"],
                "components_v4": v4["components"],
                "v4_evidence": {key: v4[key] for key in ("feature_count_a", "feature_count_b", "shared_feature_count")},
                "v4_note": v4["note"],
                **comparison,
            })
    return rows


class ASTEngine:
    def analyze(self, source_code: str, language: str):
        return analyze(source_code, language)
