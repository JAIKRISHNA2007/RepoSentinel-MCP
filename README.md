# RepoSentinel MCP

**Read-only Python codebase auditing and change-impact analysis through Model Context Protocol**

## Problem and selected use case

Maintaining an unfamiliar codebase is difficult: developers must inspect imports, change history, test files and quality issues before modifying a module. A chat model alone may guess dependencies and testing gaps without inspecting the source. RepoSentinel provides a reusable, read-only protocol interface that computes evidence from a developer-selected local Python repository. I chose this use case because I previously developed a multi-provider LLM service and document RAG pipeline during my ITech internship; understanding change impact is directly useful when extending a real Python project.

The server uses Python's `ast` to parse source without running it, a directed adjacency graph to map imports, breadth-first search over reverse edges to estimate downstream impact, and read-only Git commands to find change hotspots. It exposes these capabilities through MCP rather than binding them to one chatbot. It does not require a paid API, an LLM, or a cloud deployment. An MCP host can use these tools in its own model-driven workflow.

## Architecture

```mermaid
flowchart LR
    U[Developer] --> H[Host: Inspector or demo client]
    H --> C[MCP client session]
    C <-->|JSON-RPC over stdio| S[RepoSentinel MCP server]
    S --> A[Read-only analyzer]
    A --> P[Python AST and import graph]
    A --> G[Git history]
    A --> T[Static test mappings]
    P --> R[(Configured local repository)]
    G --> R
    T --> R
```

[Communication sequence and design](docs/architecture.md) · [MCP fundamentals](docs/mcp_fundamentals.md) · [Tool reference](docs/tools.md) · [Implementation and limitations](docs/implementation.md)

## Setup (Windows PowerShell)

Prerequisites: Python 3.11+ (tested on Python 3.12), Git, and Node.js/npm for the optional official MCP Inspector GUI. This implementation intentionally pins the installed/tested MCP Python SDK 1.29.0; current SDK documentation also describes a newer 2.x API. No additional packages or API keys are required.

```powershell
# From the project directory
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\make_demo.py
$env:REPOSENTINEL_REPO = (Resolve-Path .demo-repo).Path
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The demo script creates a fresh fictional shop repository with deliberately seeded findings and three real Git commits. It refuses to overwrite an existing destination. Use a separate authorized existing repository by setting `REPOSENTINEL_REPO` to its Git top-level path instead. Never point this tool at sensitive repositories without permission. Data is analyzed locally; repository content and path/symbol metadata returned to a third-party AI host can leave the device according to the host's privacy policy.

### Linux/macOS (bash)

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/make_demo.py
export REPOSENTINEL_REPO="$(pwd)/.demo-repo"
.venv/bin/python -m unittest discover -s tests -v
```

## Connect through the official MCP Inspector

From the project root with the repository environment variable set:

```powershell
npx -y @modelcontextprotocol/inspector@2.20.0 --web -- .\.venv\Scripts\python.exe -m reposentinel.server --repo "$env:REPOSENTINEL_REPO"
```

Open the URL printed by Inspector and connect using stdio; in the GUI the command is the absolute venv Python executable and arguments are `-m reposentinel.server --repo <absolute repository path>`. The working directory must be the project root. If the pinned Inspector release opens a different UI or the wrapper arguments are rejected, start `npx -y @modelcontextprotocol/inspector@2.20.0` and configure the command, arguments and explicit repository path in its connection form. Linux/macOS can substitute `.venv/bin/python`. Do not publish the Inspector proxy token in screenshots.

Choose **Tools → List Tools**, select `analyze_change_impact`, enter `path=shop/auth.py`, click Run Tool. Repeat with `shop/inventory.py`, then run `detect_code_issues` and `analyze_git_history`. For CLI (tested):

```powershell
npx -y @modelcontextprotocol/inspector@2.20.0 --cli --method tools/list -- .\.venv\Scripts\python.exe -m reposentinel.server --repo "$env:REPOSENTINEL_REPO"
npx -y @modelcontextprotocol/inspector@2.20.0 --cli --method tools/call --tool-name analyze_change_impact --tool-arg path=shop/auth.py -- .\.venv\Scripts\python.exe -m reposentinel.server --repo "$env:REPOSENTINEL_REPO"
```

### Alternative: included MCP-compatible local demo client

```powershell
.\.venv\Scripts\python.exe scripts\demo_client.py --repo .demo-repo
```

Open **http://127.0.0.1:8765** in your browser. Click **Connect & discover**, select a tool, enter JSON arguments and click **Call tool**. It uses the official MCP Python SDK `ClientSession` over stdio and displays actual JSON-RPC call results; it is not a mock UI. It binds only to loopback and recreates a session per operation. This is a demo client, not a full AI host.

## Features

| Tool | Operation |
|---|---|
| `analyze_repository` | Inventory Python paths, languages/file extensions, lines, tests and scan limits |
| `analyze_dependencies` | Directed import edges with file/line evidence, unresolved imports and package names |
| `detect_code_issues` | Approximate branching complexity, long functions, mutable defaults, bare except, dynamic execution and syntax errors |
| `analyze_git_history` | File modification counts in recent commits |
| `analyze_change_impact` | Direct/transitive reverse-import traversal, evidence chains and suggested tests |
| `analyze_test_gaps` | Static test-file matching; explicitly not runtime coverage |
| `generate_audit_report` | Composite evidence-based review and priorities |

Resources: `repo://overview`, `repo://analysis-policy`. Prompts: `review_change`, `repository_health_review`. Each tool is annotated as read-only, non-destructive and closed-world. Numerical and path inputs are validated, results are bounded, and errors are explicit.

## Demo expected results (fictional repository)

- 8 Python files; 5 internal import edges; 3 Git commits.
- `shop/auth.py`: 2 direct and 4 total potential dependents, including `tests/test_auth.py` and `tests/test_routes.py`.
- `shop/inventory.py`: one affected production module (`shop/payments.py`).
- Code issues: mutable default at `shop/inventory.py:1`; complexity 7 at `shop/payments.py:3`.
- 2/5 production modules statically mapped to test files (not coverage).
- Git hotspots: auth and routes each touched in 2 of 3 commits.

The fixture is transparent, reproducible and not claimed to represent a production repository. Run the server against any authorized, reasonably sized Python Git repository to see its actual results.

## Verification and submission

- 34 automated unit/protocol tests passed in the development environment. See [test log](docs/test_results.txt).
- Actual Inspector CLI discovery: [tool list](docs/inspector_cli.txt).
- The official SDK subprocess integration tests execute all seven tools, both resources and both prompts; also verify invalid arguments.
- [Evaluation questions and expected answers](docs/evaluation.xml) provide stable read-only demo checks; they are not an LLM benchmark.
- Actual Inspector CLI tool calls: [auth impact](docs/inspector_call_1.txt), [inventory impact](docs/inspector_call_2.txt), [quality issues](docs/inspector_call_3.txt), [Git history](docs/inspector_call_4.txt). All returned `isError: false`.
- [Seven live screenshot captures](screenshots/README.md) from the included SDK-based MCP-compatible client; discovery, multiple impact inputs, findings, history, invalid path error, and test mapping. These are real browser screenshots, not Inspector GUI screenshots.

## Limitations

Python static analysis only. Source imports are resolved heuristically, not with a full Python runtime resolver; dynamic imports, monkey patching, runtime calls, reexports and non-Python dependencies may be missed. Test mappings are not measured line/branch coverage. Code issue heuristics are not a comprehensive security scanner. Git counts use committed history, not working-tree diffs. No repository is changed; there is no remote cloning or arbitrary shell tool. Read-only results may still contain sensitive filenames and symbol names. Use trusted local repositories, avoid modifying files during analysis, and review results manually.

## References and related work

- [Official MCP introduction](https://modelcontextprotocol.io/docs/getting-started/intro)
- [MCP architecture](https://modelcontextprotocol.io/docs/learn/architecture)
- [Official Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [MCP Inspector](https://github.com/modelcontextprotocol/inspector)
- [Python AST documentation](https://docs.python.org/3/library/ast.html)
- [Git log documentation](https://git-scm.com/docs/git-log)

RepoSentinel combines standard static-analysis and version-control techniques behind MCP; it does not claim to invent static analysis or to replace mature tools such as standalone linters and runtime coverage systems.
