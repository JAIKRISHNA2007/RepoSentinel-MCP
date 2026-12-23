# Tool documentation

All tools return JSON structured content using the official SDK. Inputs are optional except `path` in change analysis. No tool accepts a shell command, URL, arbitrary absolute path or write operation. The operator selects the repository via an environment variable at launch.

| Tool | Parameters (default) | Output and evidence |
|---|---|---|
| analyze_repository | limit (100; 1–250) | Python paths, counts, lines, extensions, parse errors, bounds flags |
| analyze_dependencies | limit (100; 1–250) | Internal edge count, import source file and line, unresolved external roots, declared names |
| detect_code_issues | limit (100; 1–250) | Rule counts and path/line findings: complexity, mutable defaults, bare except, dynamic execution, long functions, parse error |
| analyze_git_history | commits (100; 1–500), limit (30; 1–100) | Count of commits examined and files touched; reports missing Git history as error |
| analyze_change_impact | path (required), depth (5; 1–20), limit (100; 1–250) | Distances, dependency chains, direct and transitive potential impact, tests, source line evidence |
| analyze_test_gaps | limit (100; 1–250) | Mapped/unmapped module counts, named or direct-import test matching, potential gaps |
| generate_audit_report | limit (20; 1–50) | Composite audit and priorities; tolerates missing Git history |

Example calls:
- `analyze_change_impact` with `{"path":"shop/auth.py","depth":5}` → 4 potential dependents on the sample.
- Same tool with `{"path":"shop/inventory.py","depth":2}` → 1 potential dependent.
- `detect_code_issues` with `{"limit":1}` → bounded findings and truncation flag.
- `analyze_git_history` with `{"commits":1}` → most recent commit only.
- `analyze_change_impact` with `{"path":"../private.py"}` → safe error, no traversal outside repository.

Resources:
- `repo://overview`: JSON current inventory.
- `repo://analysis-policy`: Interpretation and safety boundaries.

Prompts:
- `review_change(path)`: evidence-based potential impact and tests, read-only.
- `repository_health_review()`: structured audit and uncertainty disclosure.
