# CodeAuditor Test 7 — Cross-language validation

Extract this ZIP. Upload only the two files from one test group and one language at a time. Record the similarity score and parser status. Do not change scoring weights during this test.

## Groups
1. **01_same_task** — same task (sum positive numbers), different implementations.
2. **02_unrelated_similar_structure** — different tasks (sum positive numbers vs count long words) with similar loop/conditional shapes. This probes structural false positives.
3. **03_renamed_formatted** — same average calculation with renamed identifiers and different formatting.
4. **04_comments** — same factorial logic, one version with comments and one without. Structural similarity should not be materially changed by comments; stylometry may be affected separately.

Compare only files within the same group and language. Confirm Python native AST, JavaScript Esprima AST, and C pycparser AST statuses. C examples use standard constructs; JS examples use Esprima-compatible syntax.

These scores are experimental signals, not proof of plagiarism or AI authorship. Do not set misconduct thresholds from this small test pack. Ensure the structural engine parses cleaned source while stylometry receives the original source.
