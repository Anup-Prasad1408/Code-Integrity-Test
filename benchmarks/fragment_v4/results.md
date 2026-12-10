# Fragment similarity V1 / V4 evaluation

V1 is the existing raw fragment score. V4 is an experimental language-neutral semantic-event overlap score.
All pairs are generated from the same fragment pairs. V4 is not used for review priority or disciplinary decisions.
Related variants are assigned a shared source-lineage/algorithm-template group and never cross splits.

V4 uses no fitted parameters; train groups are reserved for future development. Validation alone selects reporting thresholds.
- Labeled fragment pairs: **103**
- Train pairs: **18**
- Validation pairs: **21**
- Held-out test pairs: **64**

## Independent source groups

| Split | Independent lineage groups | Fragment pairs |
|---|---:|---:|
| train | 3 | 18 |
| validation | 3 | 21 |
| test | 8 | 64 |

## Held-out metrics (threshold selected on validation only)

| Language | Method | Validation threshold | Test precision | Test recall | Test F1 | TP | FP | FN | Pairs | Groups |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Python | V1 raw | 100.0000 | 1.000 | 0.286 | 0.444 | 2 | 0 | 5 | 20 | 8 |
| Python | V4 experimental | 100.0000 | 0.857 | 0.857 | 0.857 | 6 | 1 | 1 | 20 | 8 |
| JavaScript | V1 raw | 100.0000 | 1.000 | 0.250 | 0.400 | 2 | 0 | 6 | 29 | 8 |
| JavaScript | V4 experimental | 100.0000 | 0.875 | 0.875 | 0.875 | 7 | 1 | 1 | 29 | 8 |
| C | V1 raw | 95.5000 | 1.000 | 0.500 | 0.667 | 3 | 0 | 3 | 15 | 8 |
| C | V4 experimental | 100.0000 | 0.833 | 0.833 | 0.833 | 5 | 1 | 1 | 15 | 8 |

## Validation metrics

| Language | Method | Precision | Recall | F1 | TP | FP | FN | Pairs | Groups |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Python | V1 raw | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 | 6 | 3 |
| Python | V4 experimental | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 | 6 | 3 |
| JavaScript | V1 raw | 1.000 | 1.000 | 1.000 | 3 | 0 | 0 | 9 | 3 |
| JavaScript | V4 experimental | 1.000 | 1.000 | 1.000 | 3 | 0 | 0 | 9 | 3 |
| C | V1 raw | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 | 6 | 3 |
| C | V4 experimental | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 | 6 | 3 |

## Evaluation notes

- Validation thresholds maximize F1; ties prefer higher precision and then the stricter threshold.
- Per-pair scores and component evidence are retained in `per_pair_results.csv`.
- Held-out precision-recall curve points are retained in `precision_recall.csv`.
- The synthetic dataset is small and hand-labeled; metrics do not establish real-world accuracy.
- V4 is an experimental candidate. No score is a finding of plagiarism or misconduct.
