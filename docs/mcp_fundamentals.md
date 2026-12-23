# MCP fundamentals

## 1. What is MCP and why is it useful?
Model Context Protocol is an open standard that lets AI applications discover and interact with external capabilities. It separates the AI host from the implementation of each system. Instead of tying repository-analysis code to one chatbot, a compatible host can discover and call RepoSentinel's tools using the agreed protocol.

## 2. What are Host, Client and Server?
- **Host:** The application that owns user interaction and manages connections. In our demo it is the local client UI or Inspector; in a model-powered app it coordinates the model and tools.
- **Client:** The protocol component that negotiates a connection, discovers the server's capabilities and sends requests.
- **Server:** The program exposing tools, resources or prompts. RepoSentinel validates requests and analyzes a configured local repository.

## 3. What are Tools, Resources and Prompts?
A tool is a named callable operation with an input schema, e.g. `analyze_change_impact`. A resource is contextual data addressed using a URI, e.g. `repo://overview`. A prompt is a reusable interaction template, e.g. `review_change`, which recommends an analysis workflow. Tools do work; resources deliver context; prompts guide how to use capabilities.

## 4. How does client/server communication work?
The local client starts the server process over stdio. The participants exchange JSON-RPC protocol messages and negotiate supported capabilities. The client discovers available tools, selects one, passes schema-conformant arguments and receives the result. With our tested SDK's lifecycle this is `initialize`, `notifications/initialized`, `tools/list`, then `tools/call`. Resources and prompts can also be listed/read or retrieved. For remote deployments MCP also supports Streamable HTTP; this project does not implement remote access.

## 5. Traditional API integration vs. MCP
A REST API usually exposes application-specific HTTP routes (e.g. the `/answer` endpoint of our earlier RAG service). Integrators read its API contract and connect it to their application. MCP adds standardized discovery and shared semantics for tools, resources and prompts that compatible AI hosts can reuse. The server can still invoke an API internally; MCP complements rather than replaces HTTP/REST. It also does not make an ordinary function inherently intelligent: the server provides its computed results, while the host can use them for reasoning.

References: https://modelcontextprotocol.io/ and https://github.com/modelcontextprotocol/python-sdk. The implementation uses the tested 1.29.0 SDK; newer protocol versions may differ in lifecycle and message details.
