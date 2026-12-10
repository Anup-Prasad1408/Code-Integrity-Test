# CodeAuditor — Student Code Integrity Auditor

A local-first Streamlit application that helps educators and reviewers examine student programming submissions using structural code analysis, stylometric features, and an optional AI-powered assignment-requirement evaluator.

> **Important:** CodeAuditor is a review-assistance tool. Similarity scores are not proof of plagiarism, and stylometric indicators are not proof that code was written by AI. Results should always be reviewed by a human.

## Features

- Upload multiple source files or paste code directly.
- Supports Python, JavaScript, and C source-code analysis.
- Structural parsing and pairwise similarity comparisons through a shared adapter registry:
  - Python: native Python `ast`
  - JavaScript: Esprima (older syntax support; not every modern ECMAScript feature)
  - C: `pycparser` (preprocessing/compiler extensions may require preparation)
- Stylometric signals such as token entropy, token diversity, comment density, indentation consistency, line length, and identifier length.
- Optional PEP-8 diagnostics for Python when `pycodestyle` is installed; style results are not authorship evidence.
- Optional LLM-based review of code against assignment requirements using Gemini or OpenAI.
- Dashboard for reviewing analysis results.
- Exportable PDF reports and source-file archives (where enabled in the app).
- Automated tests for core project functionality.

The adapter registry is the extension point for future languages: implement the `LanguageAdapter` contract, register the adapter, and add parser/fixture tests. The current release actively supports Python, JavaScript, and C only; Java and C++ are not yet end-to-end supported. The parser libraries have language and syntax limitations. For example, Esprima 4 does not support every modern JavaScript feature, and `pycparser` expects C that it can parse (some compiler extensions and complex preprocessor usage may need preprocessing). When parsing fails, check the parser status shown by the application; do not assume a fallback result is equivalent to a full AST parse.

## Requirements

- Python 3.11 or newer (Python 3.12 is recommended for the current development setup).
- Git.
- Internet access for the initial dependency installation.
- An API key only if you want to use the optional LLM evaluator.

## Run locally

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
cd YOUR-REPOSITORY
```

Replace the URL with the actual GitHub repository URL.

### 2. Create a virtual environment

**Windows PowerShell:**

```powershell
py -3.12 -m venv .venv
```

**macOS / Linux:**

```bash
python3 -m venv .venv
```

### 3. Activate the environment (optional)

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation scripts, you can skip activation and run the environment's Python executable directly (commands below). Do not weaken your machine's security settings just to activate the environment.

**Windows — without activation:**

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS / Linux:**

```bash
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Install dependencies

If you activated the environment:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If you did not activate it on Windows, use the `.venv\Scripts\python.exe` commands from the previous step.

The pinned `requirements.txt` includes the active parser dependencies (`esprima`, `pycparser`) and `pycodestyle` for Python style diagnostics.

### 5. Configure optional API access

CodeAuditor's core structural and stylometric analysis should work without an API key. The optional assignment-requirement evaluator needs a provider key.

1. Copy `.env.example` to `.env`.
2. Open `.env` and set the provider and the corresponding API key.

Example for Gemini:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_supported_gemini_model
```

Example for OpenAI:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=your_supported_openai_model
```

Use a model name currently supported by your provider and by the SDK version installed in the environment.

**Never commit `.env`, API keys, passwords, or private credentials to GitHub.** The repository should contain `.env.example` with empty placeholder values only. If a key is accidentally pushed, revoke/rotate it immediately.

### 6. Start the application

**Windows PowerShell:**

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**macOS / Linux (with the environment activated):**

```bash
streamlit run app.py
```

Streamlit will print a local address, usually:

```text
http://localhost:8501
```

Open that address in your browser.

## Run tests

With the virtual environment activated:

```bash
python -m pytest -q
```

On Windows without activation:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Typical workflow

1. Open the application in your browser.
2. Go to the code upload/analysis area.
3. Upload source files or paste code.
4. Select the correct language for files whose language cannot be inferred.
5. Add assignment requirements if you want to use the optional LLM evaluator.
6. Run the available analysis engines.
7. Review parser status, similarity results, and stylometric signals.
8. Export a report if required.

## Project structure

The exact folders may evolve as the team develops the project. The main modules are organized by responsibility:

```text
Code-Integrity-Auditor/
├── app.py
├── analyzers/       # Analysis coordination and risk/complexity helpers
├── engines/         # AST similarity, stylometry, and optional LLM evaluator
├── parsers/         # Language-specific parsing helpers
├── models/          # Shared result/data models
├── utils/           # File handling, language detection, and report generation
├── tests/           # Automated tests
├── datasets/        # Dataset documentation or permitted test data
├── .streamlit/      # Streamlit configuration
├── .env.example     # Safe template for local environment variables
├── .gitignore
├── requirements.txt
└── README.md
```

## Working together on GitHub

To avoid overwriting each other's work, use branches rather than having everyone commit directly to `main`.

### First-time setup for each teammate

```bash
git clone https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
cd YOUR-REPOSITORY
git switch -c feature/your-task
```

### Before starting work each day

```bash
git switch main
git pull origin main
git switch feature/your-task
git merge main
```

### Save and push your work

```bash
git add .
git commit -m "Describe the change"
git push -u origin feature/your-task
```

Then open a Pull Request on GitHub, review the changes, resolve any conflicts, and merge into `main` when ready.

### Team rules

- Do not commit `.venv`, `venv`, `__pycache__`, `.pytest_cache`, `.env`, or Streamlit secrets.
- Do not commit API keys or personal credentials.
- Do not edit the same module simultaneously without coordinating.
- Keep `requirements.txt` updated when adding or changing dependencies.
- Run the tests before opening a Pull Request.
- Use clear branch names, such as `feature/ast-engine`, `feature/dashboard`, or `fix/file-upload`.
- Keep test submissions synthetic or otherwise approved for sharing.

## Privacy and responsible use

- Only upload code you are authorized to review.
- If the optional LLM evaluator is enabled, selected code and assignment requirements are sent to the configured AI provider. Do not send confidential submissions unless you have permission and have reviewed the provider's data-handling terms.
- Similarity can occur naturally in beginner assignments, standard algorithms, templates, and code written from the same instructions.
- Stylometry is heuristic and can be affected by formatting, comments, language, and individual coding habits.
- Do not use a single score or indicator as the basis for an academic misconduct decision.

## Troubleshooting

### `streamlit` is not recognized

Run Streamlit through the virtual environment's Python executable:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

### Missing module error

Make sure the virtual environment is active (or use its Python executable), then reinstall dependencies:

```bash
python -m pip install -r requirements.txt
```

### Parser status shows fallback or parsing error

Check that the parser dependency is installed in the same environment running Streamlit. Confirm that the source uses syntax supported by the parser. JavaScript syntax newer than Esprima 4 or C requiring complex preprocessing may not parse successfully.

### API evaluator is unavailable

Check the provider setting, API key, model name, internet connection, and provider quota. The core analysis features should remain usable without the optional LLM service.

## AST comparison versions

All three versions are review-support signals, not determinations of plagiarism.

- **V1 (default):** the original raw AST structure, edge, token, operator-distribution, and sequence formula. The existing `similarity` key and review-priority calculation continue to use V1 for backward compatibility.
- **V2 (experimental):** pair-adaptive weighted multiset similarity. It is not corpus-trained IDF.
- **V3 (experimental):** adds language-specific normalized AST concepts, field-aware child relationships, local AST shapes, predicate/iteration/update patterns, and selected operation/API features. Identifiers and literal values are normalized rather than compared as raw names/values. It is still a heuristic and is not a semantic-equivalence proof.

V1 and V2 values are retained unchanged for historical comparison. V3 is surfaced as a candidate score and is not used for the dashboard's review-priority calculation. The Test-7 dataset is a small synthetic regression set; do not derive misconduct thresholds or accuracy claims from it.

### Run the labelled Test-7 benchmark

```bash
python -m benchmarks.run_test7
```

The benchmark writes `benchmarks/test7_results.md`. A language pair is marked **SKIPPED** when its parser is unavailable or fails to produce a valid AST. Install `requirements.txt` and rerun to exercise the Esprima JavaScript parser.

### Parser adapter contract

Each language adapter returns a `ParseResult` with the parser's native node labels/edges plus normalized labels, field-aware edges, local AST shapes, semantic-operation features, logic-pattern features, and parser-derived counts. Add a new language by implementing `LanguageAdapter`, registering the adapter in `parsers/adapters.py`, adding the extension, and adding valid/invalid syntax fixtures and benchmark examples. Unsupported or failed parsers are not treated as valid AST comparisons; lexical fallback is retained for inspection only.


## Expanded similarity benchmark

A labelled synthetic regression set is included under `benchmarks/expanded/`. It evaluates copied/transformed code, unrelated and near-miss controls, same-task alternate implementations, partial overlap, comments, renaming, statement order, and equivalent update syntax across Python, JavaScript and C.

Run it from the project root:

```bash
python -m benchmarks.run_expanded
```

The runner writes `benchmarks/expanded/results.md`. It requires valid ASTs; missing parser dependencies are reported as skipped, never as successful comparisons. This dataset is a regression aid, not a real-world accuracy benchmark and not a basis for disciplinary thresholds.
