# Interview guide

## 90-second explanation

SentinelOps is a local single-operator defensive lab. It converts four input formats into one validated event model, writes events and assets to SQLite, and produces explainable alerts using deterministic scoring and time-window correlation. Each alert has an incident with linked evidence, status, notes, and JSON export. The React console uses the same-origin FastAPI service. Knowledge retrieval is separate from detection and never controls the system; optional local model output is constrained to cited excerpts. MCP provides bounded read-only queries, not remote execution.

## Code walkthrough

1. `ingestion.py`: input models, adapters, time normalization and canonical fingerprint. Explain why validate the whole batch and why original evidence needs external preservation.
2. `models.py` and `service.py`: schema, index, unique fingerprint, foreign keys and transaction. Demonstrate concurrent duplicate imports using `test_two_writers_same_import`.
3. `detection.py`: rolling five-minute window with two pointers, grouping by asset and IP, score and alert deduplication. Explain the bucket boundary and late-arrival behavior; distinguish prioritization from confidence.
4. `api.py` and frontend: bounded query/triage endpoints, parameter binding, JSON report, loading and error states. Show the actual demo if verified locally.
5. `knowledge.py`: curated passages, lexical overlap, insufficient evidence, optional exact-quote extraction. Explain why a large vector DB and cloud LLM are unnecessary for this small corpus.
6. `mcp_queries.py` / `mcp_server.py`: validated inputs, fixed GET routes, stdio boundary. Read-only is not an authorization system.

## Likely questions

- Why SQLite? Local, small workload and simple transactions; concurrent writers and retention are limits. A higher-scale version needs measured requirements, auth, retention and appropriate storage.
- What about false positives? Investigate the linked evidence and asset context, do not automatically block; document analyst decisions.
- Why not use an LLM for detection? Determinism, reproducibility, explainability, and a safer trust boundary.
- How do you prevent injection? Typed input, SQLAlchemy parameter binding, LIKE escaping, fixed paths, React text, exact quote validation. These are controls, not a guarantee.
- How did you test? State actual results from STATUS.md, not imagined deployment metrics. Be transparent that browser and optional runtimes must be verified locally.
- What would you improve next? Authentic frontend lockfile, fresh CI, browser and SDK integration tests, richer parser coverage, secure auth if deployment is needed, retention policy and measured performance. Add cross-source identity only with evidence about collector semantics.

Do not claim personal authorship of implementation you have not reviewed. Study each component, run the tests and make your own reasoned improvements before presenting it.

## Resume bullets

- Built a local SOC application with FastAPI, SQLite, React and TypeScript to normalize four log formats, correlate authentication failures and prioritize alerts for investigation.
- Implemented role-based access, a restricted Sigma rule engine, MITRE ATT&CK mapping, interactive incident timelines and PDF evidence reports.
- Integrated local vector retrieval and citation validation with Ollama, exposed four read-only MCP tools and verified the application with 48 Python tests and Docker CI.

## Interview walkthrough

**Why use a sliding window?** Five failures can straddle a fixed clock boundary. I order events by timestamp, group by asset and source IP, and move the left edge forward as events expire. Five failures in an inclusive five-minute window trigger review. The threshold is a heuristic.

**How do you handle a crash during Wazuh ingestion?** The cursor and new records commit together. If a batch fails, the next sync retries from the previous position. Fingerprints suppress exact repeats. Rotation can still lose unread lines. I tested this with synthetic files.

**How do you prevent fabricated citations?** The model can choose only sentence indices. The backend validates them and reconstructs text from the selected sources. This protects citation fidelity. Analysts still need to verify relevance.

**What would you change for production?** Replace shared role tokens with individual identities, enforce retention limits, protect audit history, benchmark concurrent ingestion and validate the connector against an authorized live deployment.
