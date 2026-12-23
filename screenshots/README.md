# Genuine MCP-compatible client screenshots

Captured from the local `scripts/demo_client.py` browser interface connected to the actual RepoSentinel process through the official SDK `ClientSession` over stdio on the fictional Git fixture. All request results were checked before capture. These are not simulated response screenshots and are not official Inspector GUI captures; the official Inspector CLI discovery and calls are also saved in `docs/`.

| Screenshot | Verification |
|---|---|
| [01_tool_discovery.png](01_tool_discovery.png) | Connected protocol session; seven tools, two resources and two prompts |
| [02_analyze_change_impact.png](02_analyze_change_impact.png) | Auth file: four potential dependents, two direct |
| [03_analyze_change_impact.png](03_analyze_change_impact.png) | Inventory file: one potential dependent |
| [04_detect_code_issues.png](04_detect_code_issues.png) | Two intentional findings in fixture |
| [05_analyze_git_history.png](05_analyze_git_history.png) | Three actual local sample commits |
| [06_analyze_change_impact.png](06_analyze_change_impact.png) | Invalid path correctly rejected |
| [07_analyze_test_gaps.png](07_analyze_test_gaps.png) | Static test mapping results |

Reproduce by running the demo script as described in README, clicking Connect & discover and executing the corresponding tools. Do not include tokens, personal data or secrets in any additional screenshots.
