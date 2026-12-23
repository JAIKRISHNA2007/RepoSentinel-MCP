# Implementation, testing and known limitations

## Design decisions
- Python 3.12 and MCP SDK 1.29.0 were available in the development environment, so that version was pinned rather than mixing a newer API with untested code. The Python standard library supplies AST, BFS, subprocess and unittest; no paid service or extra analysis dependencies were required.
- No database is needed: analyze a real working tree and its Git history on demand. The sample is explicitly fictional and deliberately includes two findings. Real Git commits are generated locally by the demo script solely for reproducibility.
- The source scan excludes hidden directories, common build/env/vendor directories and symlinks. It caps files (1,500), each Python file (1 MB) and total source bytes (20 MB). Results use bounded rows and report truncation; local imports are resolved approximately and ambiguous modules omitted.
- No source code execution, arbitrary shell commands, remote cloning or modifications. Git is invoked with fixed read-only commands, arguments and timeout. Use trusted local repositories; this is not a hardened multi-tenant sandbox and concurrent filesystem changes can affect results. The audit report performs several scans, so avoid modifying the repository during a call.
- Complexity is a simple branching metric with threshold 7; it is not Radon or full cyclomatic analysis. Test mapping does not run tests and is not runtime coverage. Git counts are recent reachable history, with rename detection disabled and merges potentially undercounted. Results include filenames and identifiers, not raw source lines; review disclosure risks before using a remote LLM host.

## Development issues encountered
1. The installed SDK was version 1.29.0, although current official docs describe v2. Used tested v1 FastMCP API and pinned the dependency.
2. First protocol test found bare `dict` return type did not yield structured content. Updated tool decorators to explicit `structured_output=True` and typed `dict[str, Any]`; reran: all 34 tests passed.
3. Initial Chromium launch failed because the browser binary was not installed at `/usr/lib/chromium/chromium`. A first browser installation failed due a download reset. Recovered Chromium through an available package registry; captured seven real browser screenshots from the included SDK-based MCP client.
4. Inspector CLI discovery succeeded, but initial tool calls used its default sanitized child-process environment and analyzed the wrong directory. Added explicit `--repo` startup option, then confirmed four independent tool calls with `isError: false`. The installed SDK emitted a dependency-level Pydantic settings warning on startup; it did not prevent any protocol call or test.

5. During local Windows testing, `pip` initially installed MCP into a different Python environment. Using `python -m pip install -r requirements.txt` resolved the import error. The direct Git analyzer worked, but the Git-history MCP call stalled. Redirecting Git subprocess stdin to `subprocess.DEVNULL` isolated it from MCP stdio; the Git-history MCP call then completed successfully on Windows. All 34 automated tests also passed on the development environment after this change. The precise underlying hang mechanism was not independently proven.

## Testing methodology
- Analyzer tests use temporary reproducible Git fixtures and targeted edge cases (relative/absolute imports, cycles, path rejection, malformed syntax, symlinks, manifest redaction, no code execution, limits, no Git history).
- Integration test spawns the actual MCP server process, initializes protocol session, lists seven tools, two resources and two prompts, executes all tools, checks a second impact depth, rejects invalid input, reads both resources, and retrieves both prompts.
- Inspector CLI provides independent client verification, not mocked network output.
- Evaluation XML includes ten stable fixture-answer checks; no live AI model evaluation was performed.
