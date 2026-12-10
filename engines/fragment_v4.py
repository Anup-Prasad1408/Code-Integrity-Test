"""Experimental, language-neutral fragment similarity candidate (V4)."""
from collections import Counter


_FAMILIES = {
    "operations": ("OPERATOR:", "OPERATION:"),
    "control_flow": ("BRANCH_PREDICATE:", "LOOP_"),
    "dataflow": ("ACCUMULATOR_UPDATE:", "ASSIGNMENT_ROLE:"),
    "calls": ("CALL_CATEGORY:",),
    "returns": ("RETURN:",),
    "declarations": ("DECL:",),
}


def _jaccard(left: Counter, right: Counter) -> float | None:
    if not left and not right:
        return None
    keys = set(left) | set(right)
    union = sum(max(left[key], right[key]) for key in keys)
    return sum(min(left[key], right[key]) for key in keys) / union if union else None


def compare_v4_features(features_a: list[str], features_b: list[str]) -> dict:
    """Compare semantic events with unweighted multiset Jaccard.

    The representation omits parser wrappers and uses no language-specific score
    weights. Per-family values are evidence only; the score is one pooled Jaccard.
    """
    left, right = Counter(features_a), Counter(features_b)
    score = _jaccard(left, right)
    components = {}
    for family, prefixes in _FAMILIES.items():
        left_family = Counter({key: count for key, count in left.items() if key.startswith(prefixes)})
        right_family = Counter({key: count for key, count in right.items() if key.startswith(prefixes)})
        value = _jaccard(left_family, right_family)
        components[family] = None if value is None else round(value * 100, 1)
    return {
        "score": None if score is None else round(score * 100, 1),
        "components": components,
        "feature_count_a": sum(left.values()),
        "feature_count_b": sum(right.values()),
        "shared_feature_count": sum((left & right).values()),
        "note": "Experimental semantic-event overlap; not calibrated for misconduct or review-priority decisions.",
    }
