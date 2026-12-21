# Architecture

## Event and incident lifecycle

```mermaid
flowchart TD
    A[Import or Wazuh batch] --> B{Valid batch?}
    B -->|No| C[Reject without advancing cursor]
    B -->|Yes| D[Begin SQLite transaction]
    D --> E{Known fingerprint?}
    E -->|Yes| F[Count duplicate]
    E -->|No| G[Persist event and asset]
    G --> H[Evaluate thresholds and Sigma]
    H --> I[Create linked alerts and incidents]
    I --> J[Commit batch and cursor]
    F --> J
    J --> K[Rank active alerts]
    K --> L[Review evidence and triage]
    L --> M[Export PDF or JSON]
```

## Knowledge and trust boundaries

```mermaid
flowchart TD
    U[Analyst question] --> R[Lexical retrieval]
    U -. Optional .-> V[Local embeddings]
    K[Curated passages] --> R
    K --> V
    V --> S[Rank up to three passages]
    R --> S
    S --> Q{Relevant sources?}
    Q -->|No| A[Insufficient evidence]
    Q -->|Yes| P[Display retrieved text]
    Q -->|Generation enabled| O[Ollama selects sentence indices]
    O --> T{Valid indices?}
    T -->|Yes| C[Rebuild exact cited sentences]
    T -->|No or timeout| P
```

## Boundaries and trade-offs

- FastAPI owns the write path and serves the built UI from one origin. A separate Vite dev process is only for development. MCP is a thin optional read-only client, not another data owner.
- Ingestion first validates the entire batch. `BEGIN IMMEDIATE` serializes writers, fingerprint primary keys deduplicate, asset observation bounds and alerts/incidents commit together. SQLAlchemy binds query parameters. On failure the request rolls back.
- UTC timestamps are stored in fixed-width ISO form for ordered indexes. The correlation index is `(asset, kind, ip, timestamp)`. For affected groups, events are sorted and a two-pointer sliding window makes the scan linear after ordering. Database and import caps bound this educational workload. No load benchmark is claimed.
- Alerts are immutable in rule/evidence after creation; analysts update status and append notes. Incidents have a one-to-one association with alerts. The model intentionally avoids complex incident merge or assignment workflows.
- Knowledge operates on curated snippets, not arbitrary user files. Optional model output is constrained to exact sentences, with deterministic retrieval fallback. The model is never in the detection or write path.
- SQLite is sufficient for a local single-operator lab. There is no external broker, vector database, privileged collector or Kubernetes.
