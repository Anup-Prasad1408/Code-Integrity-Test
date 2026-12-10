# CodeAuditor engine upgrade and validation report

## Summary

This package builds on the user's stabilized CodeAuditor project. The dashboard-facing V1 and V2 scores are retained. A new V3 candidate adds higher-level logic patterns and is exposed in the UI/PDF for evaluation, but V1 remains the default score and the input to the review-priority indicator.

## Implemented changes

### Parser architecture

- Python, JavaScript and C now enter analysis through the same registered adapter interface. The prior separate Python AST traversal has been routed through `PythonAdapter`.
- `ParseResult` keeps the parser-native node labels and edges and adds normalized labels, field-aware edges, local AST-shape features, operation/API features, logic-pattern features and parser-derived counts.
- The registry now normalizes language lookup, validates adapter methods and extensions, rejects duplicate languages/extensions, checks parser return types and reports unsupported languages with unknown syntax validity (`None`).
- C comment stripping was moved to `parsers/source_utils.py`, removing the adapter-to-engine circular import.
- Shared source utilities preserve comments' line positions and quoted content. The JavaScript comment scanner includes a conservative regular-expression-literal heuristic; it is not intended to replace a full JavaScript lexer.

### AST evidence and comparison safety

- Python/JavaScript/C adapters emit both parser-native and normalized features. Normalization removes identifier/literal values while retaining syntax roles and selected operations.
- Parser failures and unavailable parsers still produce a labelled lexical fallback for inspection, but fallback tokens are no longer treated as AST evidence for pairwise similarity. Comparisons require two valid AST parses.
- Existing V1 and V2 calculations and output fields remain unchanged for valid parsed submissions. The legacy `similarity` key remains mapped to V1.
- V3 adds predicate, iteration and update patterns; field-aware/local AST shape; normalized AST structure; selected operation/API; token; and normalized sequence features.
- V3 is explicitly experimental. It is not used to calculate the current review-priority score. The small synthetic Test-7 dataset is not suitable for setting disciplinary thresholds.

### Dashboard and PDF

- Audit Results now display the V3 candidate alongside V1/V2 and expose a V3 component breakdown.
- PDF comparison tables include V1, V2 experimental and V3 experimental columns. The report states that V1 remains the default and that scores do not prove misconduct.
- Existing PDF escaping protections remain in place.

### Regression coverage

- Added tests for registry validation, unknown parser status, adapter normalization, fallback comparison blocking, V3 ranking/invariance, mocked JavaScript AST traversal, comment stripping and PDF V3 output.
- Added `benchmarks/run_test7.py` and included the labelled Test-7 sample set so the version comparison can be repeated locally.

## Automated test results in this execution environment

- Runtime: **Python 3.13.5** (Linux container; not the user's Windows Python 3.12.3 environment).
- `python -m pytest -q -p no:cacheprovider`: **42 passed**.
- `python -m compileall -q -f app.py engines parsers analyzers models utils tests benchmarks`: passed.
- Python native AST path: exercised.
- C `pycparser` AST path: exercised.
- JavaScript adapter feature traversal: exercised with an Esprima-shaped AST test double.
- Actual Esprima package: **not installed in this execution environment**; network access was unavailable, so the four JavaScript Test-7 benchmark pairs were explicitly skipped. The project requirements still include `esprima==4.0.1`. The user's earlier Windows Test-7 report showed Esprima parsing the original dataset successfully, but this upgraded adapter was not re-executed against that exact Windows environment here.
- Streamlit UI runtime: not launched in this environment because Streamlit is not installed here. `app.py` syntax compilation passed.
- PDF generation and extraction: exercised by the reporting tests, including V3 comparison columns.
- Optional Gemini/OpenAI requests: not made; provider credentials and network access are user-specific.

## Test-7 V3 candidate results

The results below use actual Python and C AST parsers in this environment. JavaScript was skipped here because Esprima was unavailable.

| Group | Language | V1 | V2 | V3 |
|---|---|---:|---:|---:|
| Same task, different implementation | Python | 57.2% | 52.1% | 67.8% |
| Similar structure, unrelated task | Python | 69.6% | 62.3% | 65.1% |
| Renamed/reformatted | Python | 75.5% | 75.7% | 93.4% |
| Comments only | Python | 100.0% | 100.0% | 100.0% |
| Same task, different implementation | C | 70.7% | 68.5% | 89.0% |
| Similar structure, unrelated task | C | 75.1% | 71.6% | 67.6% |
| Renamed/reformatted | C | 93.9% | 93.6% | 95.5% |
| Comments only | C | 100.0% | 100.0% | 100.0% |

V3 reverses the same-task/unrelated ordering for the Python and C pairs tested, but the Python gap is only 2.7 percentage points and the benchmark has one pair per group/language. This is an encouraging regression check, not a general accuracy result. Do not promote V3 to the default until a larger held-out benchmark supports it.

## Re-run commands on Windows

From the project root, using the user's Python 3.12 environment:

```powershell
.\.venv312\Scripts\python.exe -m pytest -q -p no:cacheprovider
.\.venv312\Scripts\python.exe -m benchmarks.run_test7
.\.venv312\Scripts\python.exe -m streamlit run app.py
```

The first command checks the full suite, the second should exercise JavaScript as well when Esprima is installed, and the third launches the dashboard. No code changes should be required for these checks.

## Known limitations

- Esprima 4.0.1 does not support all modern JavaScript syntax.
- `pycparser` needs C source compatible with its grammar; complex macros, platform headers and compiler extensions may require preprocessing.
- Current support is Python, JavaScript and C only. Java/C++ are not end-to-end supported.
- Static AST feature similarity cannot establish that two submissions have equivalent behavior or that misconduct occurred.
- Stylometry is a heuristic and cannot reliably identify AI authorship.

## Expanded benchmark (36 labelled pairs)

An additional synthetic benchmark is now included at `benchmarks/expanded/`, with 12 scenarios across Python, JavaScript and C (36 total manifest pairs). It covers same-task alternate implementations, unrelated programs with similar structure, renamed/reformatted code, comment-only changes, declaration reordering, partial code overlap, equivalent update syntax, near-miss logic, and copied code with added context.

Executed in this container:

- **36 manifest pairs**.
- **24 valid AST comparisons completed**: 12 Python and 12 C.
- **12 JavaScript pairs skipped** because Esprima was not installed and network access was unavailable. These are explicitly reported as skips, not passes.
- **0 fixture or runner errors**.
- Full automated suite: **42 passed**.
- `compileall` for application, engines, adapters, tests and benchmarks: passed.

V3 relation-family averages on the completed Python/C pairs:

| Language | Copy-like transformations | Negative controls | Difference |
|---|---:|---:|---:|
| Python | 88.8% | 53.9% | +34.9 points |
| C | 94.5% | 51.2% | +43.3 points |

Same-task alternate implementations and partial shared code are treated as ambiguous controls, not as automatic positive plagiarism pairs. A same task may have independent implementations; shared helper code may come from a common assignment or starter code. There are also near-miss negative controls that still score around 59–65% with V3. These results therefore support continued experimentation, not a universal cutoff or production accuracy claim.

Run the expanded benchmark on a machine with all parser dependencies installed (especially Esprima for JavaScript):

```bash
python -m benchmarks.run_expanded
```

The detailed pair-level output is written to `benchmarks/expanded/results.md`.
