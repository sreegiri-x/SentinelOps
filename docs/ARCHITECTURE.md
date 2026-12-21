# Architecture

```mermaid
flowchart LR
    O[Operator] --> UI[React console]
    UI --> API[FastAPI REST]
    F[Authorized text / JSON] --> API
    API --> N[Normalize and validate]
    N --> S[Transactional ingestion]
    S --> D[Deterministic rules]
    S <--> DB[(SQLite)]
    D <--> DB
    API --> Q[Bounded reads / triage]
    Q <--> DB
    API --> R[Hybrid retrieval]
    W[Wazuh log] --> N
    D --> G[Sigma selections]
    Q --> P[Timeline and reports]
    KB[Curated local passages] --> R
    R -. optional exact excerpt selection .-> L[Loopback Ollama]
    C[Trusted MCP client] --> M[Stdio MCP adapter]
    M -->|Fixed GET routes| API
```

## Boundaries and trade-offs

- FastAPI owns the write path and serves the built UI from one origin. A separate Vite dev process is only for development. MCP is a thin optional read-only client, not another data owner.
- Ingestion first validates the entire batch. `BEGIN IMMEDIATE` serializes writers, fingerprint primary keys deduplicate, asset observation bounds and alerts/incidents commit together. SQLAlchemy binds query parameters. On failure the request rolls back.
- UTC timestamps are stored in fixed-width ISO form for ordered indexes. The correlation index is `(asset, kind, ip, timestamp)`. For affected groups, events are sorted and a two-pointer sliding window makes the scan linear after ordering. Database and import caps bound this educational workload. No load benchmark is claimed.
- Alerts are immutable in rule/evidence after creation; analysts update status and append notes. Incidents have a one-to-one association with alerts. The model intentionally avoids complex incident merge or assignment workflows.
- Knowledge operates on curated snippets, not arbitrary user files. Optional model output is constrained to exact sentences, with deterministic retrieval fallback. The model is never in the detection or write path.
- SQLite is sufficient for a local single-operator lab. There is no external broker, vector database, privileged collector or Kubernetes.
