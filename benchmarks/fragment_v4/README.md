# Fragment V1 / V4 evaluation set

Run from the project root with `python -m benchmarks.run_fragment_v4`.

`manifest.csv` points to synthetic source examples and labels function-pair correspondences by zero-based extraction order. Every cross-product pair for a source-file pair is evaluated; only declared correspondences are positive. `lineage_id` groups related source variants and algorithm templates; all rows in a lineage must stay in one split. The evaluator also rejects exact source files reused across splits. The manifest includes additional renamed equivalents, generic-loop negatives, unrelated accumulators, and tiny literal-return hard negatives in Python, JavaScript, and C.

The training split is retained for future model development. V4 currently has no fitted parameters: it is an unweighted multiset Jaccard score over language-neutral semantic events. Validation data alone selects each language and score's F1-maximizing reporting threshold. The held-out test split does not influence threshold selection. Reports include independent lineage-group counts separately from pair counts and include the conventional zero-recall precision-recall endpoint.

Outputs:

- `results.md`: validation-selected thresholds and separate validation/held-out precision, recall, F1.
- `per_pair_results.csv`: both raw V1 and V4 scores with source locations and component evidence for the same fragment pairs.
- `precision_recall.csv`: held-out precision-recall curve points per language and score.

The examples are small synthetic fixtures. Partial-overlap labels identify the shared helper as a positive match and compare the different main functions as negative matches. Rows and lineage groups remain correlated within the synthetic scenarios; these results are diagnostic, not a real-world accuracy claim or a basis for misconduct decisions.
