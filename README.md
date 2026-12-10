# CodeAuditor — Student Code Integrity Auditor

**A local-first review workspace for examining code structure, similarity, coding-style signals, and assignment requirements.**

CodeAuditor brings several complementary analysis techniques into one Streamlit application. It helps educators and reviewers compare submissions, inspect evidence in source context, and prioritize work for human review. It does not make misconduct findings.

> **Responsible use:** Similarity scores are not probabilities of plagiarism, and code style is not evidence of AI authorship. Treat every result as a lead to inspect, not a conclusion.

## Contents

- [Overview](#overview)
- [Features](#features)
- [Analysis methods](#analysis-methods)
- [Fragment analysis](#fragment-analysis)
- [AI authorship limitations](#ai-authorship-limitations)
- [Technology](#technology)
- [Architecture](#architecture)
- [Project structure](#project-structure)
- [Installation](#installation)
- [Configuration](#configuration)
- [Using CodeAuditor](#using-codeauditor)
- [Screenshots](#screenshots)
- [Tests and benchmarks](#tests-and-benchmarks)
- [Limitations](#limitations)
- [Future work](#future-work)
- [Contributing and license](#contributing-and-license)

## Overview

CodeAuditor is a local-first application for reviewing student code submissions. A single similarity score can miss meaningful differences or overstate common code: students may share starter code, solve the same task independently, or arrive at similar structures for routine algorithms. CodeAuditor therefore presents separate structural, token/pattern, stylometric, and fragment-level signals so a reviewer can compare the evidence in context.

The workspace accepts multiple submissions, runs available analysis, and brings per-file results, pair comparisons, and a compact Final Analysis Summary into the Overview. Reviewers can open the detailed Audit Results page and use the side-by-side viewer to inspect source, diffs, and stored fragment evidence.

## Features

- Source analysis for **Python, JavaScript, and C**, subject to each parser's syntax support.
- Parser adapters that normalize code into shared structural and token evidence.
- Whole-file AST/structural similarity variants, with V1 as the established dashboard signal.
- Stylometry features such as token diversity, comment density, indentation consistency, and line/identifier characteristics.
- Function-level fragment evidence using Fragment V1 and experimental Fragment V4.
- Complexity counts and review-priority signals to help organize manual review.
- Side-by-side source comparison with line numbers, syntax highlighting, textual diff, wrapping, match navigation, and fragment evidence views.
- PDF and TXT input validation, workspace management, per-file deletion, and source downloads.
- Final Analysis Summary on Overview and detailed Audit Results as a separate page.
- PDF report and source archive export where available in the application.
- Optional LLM-based assignment-requirement review using Gemini or OpenAI. It is separate from similarity and stylometry analysis.

The parser registry currently activates Python, JavaScript, and C adapters. Java and C++ parser files are not currently registered as supported end-to-end languages.

## Analysis methods

| Method | What it examines | How to use the result |
|---|---|---|
| AST / Structural (V1) | Parsed program structure and organization | Established whole-file structural comparison; the dashboard's default signal. |
| AST / Structural (V2, V3) | Alternative weighted, normalized, and semantic-pattern features | Experimental comparison variants; interpret alongside source and parser status. |
| Token / Pattern | Token sequences and code patterns | Complement structural evidence, especially where parsing is unavailable or patterns are informative. |
| Stylometry | Token entropy/diversity, comments, indentation, line and identifier characteristics | Heuristic coding-style profile; not an author identity or AI detector. |
| Fragment V1 | Function-level structural evidence | Locate and inspect potentially similar code fragments and their source ranges. |
| Fragment V4 | Language-neutral semantic-event overlap | Experimental fragment comparison; not used in review-priority calculations. |
| Complexity | Branches, loops, functions, classes, and related counts | Summarize code structure and help reviewers navigate submissions. |
| Review priority | Existing similarity and analysis signals | Helps order manual review; it is not a finding or probability of misconduct. |
| Optional LLM review | Submitted code against reviewer-provided assignment requirements | Requirement-focused feedback from the configured provider; not plagiarism or AI-authorship detection. |

These methods produce different forms of evidence. A high score, matching fragment, style signal, or review-priority value must not be interpreted independently as proof of plagiarism or misconduct.

## Fragment analysis

Fragment comparison helps reviewers find potentially similar functions or methods without requiring two entire files to match. Structural features can remain comparable when identifiers or formatting change, while the viewer links stored matches back to source-line ranges for direct inspection.

- **Fragment V1** is the existing structural fragment comparison.
- **Fragment V4** compares language-neutral semantic-event multisets. It is an experimental candidate and is not part of the review-priority calculation.

V4 scores are not calibrated probabilities. Its current benchmark is small and synthetic; see [the benchmark report](benchmarks/fragment_v4/results.md) and its limitations before drawing conclusions.

## AI authorship limitations

CodeAuditor does **not** include a validated, calibrated AI-authorship detector.

- Similarity does not establish whether code was written by a person or generated by AI.
- Stylometry measures coding-style signals; it does not identify AI-written code.
- The optional LLM feature checks code against assignment requirements. It is not an AI detector.
- The application can report when AI-authorship evidence is unavailable; it does not infer an authorship probability from similarity or style.
- Human-written and AI-generated code can share characteristics, and both vary with language, task, experience, and editing.

Do not use CodeAuditor alone to make academic-integrity decisions.

## Technology

| Technology | Use in this project |
|---|---|
| Python | Application, parsers, and analysis engines |
| Streamlit | Interactive application and workspace UI |
| Python `ast` | Native Python parsing and structural analysis |
| Esprima | JavaScript parsing |
| pycparser | C parsing |
| Plotly | Interactive result visualizations |
| pypdf | PDF text extraction and validation |
| ReportLab | PDF report generation |
| Google GenAI / OpenAI SDKs | Optional requirement review |
| python-dotenv | Load local environment configuration |
| pycodestyle | Python style diagnostics where used |
| pytest | Automated test suite |

Pinned runtime dependencies are listed in [`requirements.txt`](requirements.txt); pytest is listed in [`requirements-dev.txt`](requirements-dev.txt).

## Architecture

```mermaid
flowchart LR
    U[Upload or paste source] --> V[File and source validation]
    V --> X[PDF text extraction when applicable]
    V --> L[Language detection or selection]
    X --> L
    L --> R[Parser registry and language adapters]
    R --> E[AST, structural, token and pattern analysis]
    R --> S[Stylometry and complexity analysis]
    R --> F[Fragment V1 and experimental V4]
    E --> A[Stored analysis results and comparison evidence]
    S --> A
    F --> A
    A --> O[Overview and Final Analysis Summary]
    A --> D[Audit Results and side-by-side comparison]
    A --> P[PDF report and source archive]
    Q[Optional provider and assignment requirements] --> G[LLM requirement review]
    A --> G
    G --> A
```

Language-specific parsing is isolated behind the adapter contract and registry in `parsers/`. A new adapter can be added by implementing and registering that interface, then adding parser and fixture tests; the shared analysis flow can continue to consume normalized results.

## Project structure

```text
.
├── app.py
├── analyzers/                 # Complexity, risk, and similarity coordination
├── benchmarks/                # Synthetic benchmark runners, manifests, and reports
│   ├── expanded/
│   └── fragment_v4/
├── datasets/                  # Dataset documentation
├── engines/                   # AST, stylometry, optional LLM, and Fragment V4
├── models/                    # Shared analysis result models
├── parsers/                   # Adapter interface, registry, and language parsers
├── tests/                     # Unit and integration-oriented tests
├── utils/                     # File validation, comparison, summary, and reporting
├── .streamlit/                # Streamlit configuration
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

Local environments, secrets, caches, uploaded submissions, and temporary outputs are intentionally omitted.

## Installation

Use Python 3.11 or newer. A repository clone URL is not configured in this checkout; replace `<repository-url>` with the URL supplied by the project maintainer.

```powershell
git clone <repository-url>
cd <repository-folder>
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m streamlit run app.py
```

If PowerShell execution policy prevents virtual-environment activation, leave it inactive and call the environment executable directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Streamlit prints the local application address, typically `http://localhost:8501`.

## Configuration

Core parsing, similarity, stylometry, and workspace analysis do not require an API key. The optional LLM requirement review uses one configured provider. The application reads Streamlit secrets or process environment variables; `python-dotenv` also loads a local `.env` file. This repository currently has no `.env.example` template.

| Variable | Required? | Purpose |
|---|---|---|
| `LLM_PROVIDER` | Optional; defaults to `gemini` | Selects `gemini` or `openai` for the optional requirement review. |
| `GEMINI_API_KEY` | Required only for Gemini review | Authenticates to the Gemini provider. |
| `GEMINI_MODEL` | Optional | Overrides the configured Gemini model default. |
| `OPENAI_API_KEY` | Required only for OpenAI review | Authenticates to the OpenAI provider. |
| `OPENAI_MODEL` | Optional | Overrides the configured OpenAI model default. |

For local use, create a `.env` file with only the selected provider's settings, for example:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=replace_with_your_own_key
# GEMINI_MODEL=optional_model_name
```

For OpenAI, set `LLM_PROVIDER=openai` and `OPENAI_API_KEY` instead. Model defaults are defined by the application. Never commit `.env`, provider credentials, or confidential student submissions. When LLM review is enabled, the selected code and assignment requirements are sent to that provider; review its data-handling terms and obtain the necessary authorization first.

## Using CodeAuditor

1. Start the app and open **Upload & Analyze**.
2. Add source files or paste code. Current upload formats are `.py`, `.js`, `.c`, `.txt`, and `.pdf`.
3. Select a language for generic TXT/PDF source when the application cannot infer it.
4. Review the workspace, select files as needed, then run analysis.
5. Open **Overview** for combined analysis and the Final Analysis Summary, or **Audit Results** for detailed per-file and pairwise evidence.
6. Select a pair in the comparison viewer. Inspect full source or fragment evidence, navigate matches, and review line-level changes in context.
7. Review parser status and source ranges before interpreting results. Use optional requirement review only when configured and appropriate.
8. Download the selected source or source archive, or export a report where available.
9. Delete an individual workspace file with its per-file action when needed. The separately confirmed clear-workspace action removes the entire workspace.

### Input limits and PDF behavior

The current validation limits are 5 MB per file, 20 files per batch, 200,000 source lines, and 1,000,000 characters per source line. PDFs are limited to 250 pages and 1,500,000 extracted text characters. PDF processing extracts selectable text; scanned-image OCR is not supported. TXT and PDF files are subject to code/content validation, and parsing may fail for unsupported syntax or invalid source.

## Screenshots

There are no genuine application screenshots committed in the repository at this time. Screenshots can be added to a documentation image folder in a future update, then embedded here after they are checked into the project.

## Tests and benchmarks

Run the test suite from the repository root:

```powershell
python -m pytest -q
```

The suite covers engines, parser adapters and registry, file/input validation, workspace uploads, fragment analysis, comparison viewing, summaries, and reporting. The latest recorded full-suite run for this checkout completed with **133 passed**; rerun the command after changes to verify the current state.

Synthetic benchmark reports are checked in under `benchmarks/`:

- [`benchmarks/expanded/results.md`](benchmarks/expanded/results.md): 36 of 36 labeled synthetic whole-file comparisons completed, with no skipped comparisons or runner errors in that report.
- [`benchmarks/fragment_v4/results.md`](benchmarks/fragment_v4/results.md): 103 labeled fragment pairs, including 64 held-out pairs across eight lineage groups. On this small synthetic test split, V4 F1 is 0.833–0.875 across Python, JavaScript, and C. These are exploratory results, not real-world validation.
- [`benchmarks/test7_results.md`](benchmarks/test7_results.md): a historical snapshot with eight completed and four skipped comparisons; the skipped JavaScript pairs reflect parser availability at the time of that run.

Benchmark evaluation is separate from the pytest suite. No browser or viewport verification is claimed here. Similarity benchmark outcomes do not establish misconduct or calibrated detection accuracy.

## Limitations

- There is no validated AI-authorship detector.
- Similarity and review-priority scores need human interpretation and are not proof of misconduct.
- Fragment V4 is experimental and evaluated on a small synthetic dataset.
- JavaScript parsing depends on Esprima syntax support; not every modern ECMAScript feature is accepted.
- C parsing depends on pycparser-compatible source; compiler extensions and complex preprocessing may need preparation.
- Java and C++ are not currently registered end-to-end parser adapters.
- Scanned PDF OCR is unsupported; PDF analysis requires extractable text.
- Optional LLM review depends on provider availability, model behavior, and the quality of reviewer-provided requirements.

## Future work

Possible areas for future development include broader and independently reviewed benchmark datasets, improved semantic fragment features and false-positive analysis, additional language adapters, clearer evidence explanations, and continued UI and performance refinement. These are opportunities, not current capabilities or commitments.

## Contributing and license

Contributions should include a focused description, relevant tests or synthetic fixtures, and benchmark context for changes to analysis behavior. Before opening a pull request, run `python -m pytest -q` and review the resulting diff. Do not include API keys, private submissions, generated environments, or other sensitive material. Use the repository host's issue and pull-request workflows once a public project URL is provided; no repository URL is configured here.

There is no `LICENSE` file in this repository. No license is asserted by this README; check with the project owner before redistributing or reusing the software.
