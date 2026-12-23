# Architecture and communication

The host is the user-facing environment (Inspector or the included SDK demo client); it owns the client session. The client starts the Python MCP server process and keeps its stdin/stdout transport open. The server reads only the configured repository and returns tool results; it never executes its source. Inspector and demo clients can invoke tools directly without an LLM.

```mermaid
sequenceDiagram
    actor D as Developer
    participant H as Host
    participant C as MCP Client
    participant S as RepoSentinel Server
    participant R as Source files / Git
    D->>H: Connect
    H->>C: Create stdio session
    C->>S: initialize (version, capabilities)
    S-->>C: Server info and capabilities
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: Names, descriptions, input schemas
    D->>H: Select analyze_change_impact
    H->>C: path=shop/auth.py
    C->>S: tools/call with arguments
    S->>S: Validate path and depth
    S->>R: Parse files, build reverse import graph
    R-->>S: Source / metadata
    S-->>C: Structured result or tool error
    C-->>H: Actual response
    H-->>D: Evidence paths and suggested tests
```

JSON-RPC is the protocol's message structure. Stdio transports messages as separate JSON records over the local child process streams. Diagnostics go to stderr so stdout stays usable by MCP. The tools/list response includes schemas derived from Python annotations. In a model-enabled host the model may propose a tool call; host/client mediate it. The Inspector or demo user makes the selection explicitly.

An edge `A → B` represents A importing B. When B changes, traverse the reversed edges with BFS, marking each visited file and tracking parent pointers. This returns shortest observed chains, terminates even with cyclic imports, and supports bounded depth. It cannot establish runtime behavior. The source tree scanning, analysis, and report are deterministic for an unchanged repository.
