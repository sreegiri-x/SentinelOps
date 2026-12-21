# Security and deployment limitations

**Educational / authorized use only.** The default service is local-only (native loopback; Compose publishes loopback only). The Docker service listens inside its container on all interfaces for port mapping; other containers on that network may reach it. Do not expose it via reverse proxy, tunnel, LAN port binding or public hosting. Optional role tokens restrict API operations. Without them any local caller can read and modify data. See [access setup](OPERATIONS.md). TLS, per-person identities and forensic chain of custody are outside this lab.

## Controls implemented

- Typed, bounded imports; fixed formats; timezone/IP validation; input size caps; whole-batch rollback; generic validation error messages; event and note capacity limits.
- SQLite parameter binding via SQLAlchemy; literal substring search escapes LIKE wildcard characters. No arbitrary SQL, shell, file paths or URLs in the HTTP/MCP interface. Demo and KB paths are fixed internally.
- Host checks, same-origin write checks, JSON-only writes, no CORS, no sniffing, restrictive CSP, no caching. The UI renders logs and notes as React text, not raw HTML. UI escaping has not been browser-tested. Origin checks do not authenticate local callers.
- MCP uses stdio with fixed loopback GET URLs, limited query parameters and bounded response bytes. A client may forward returned content to its own model/provider; configure only a trusted client, and use synthetic data when testing. Read-only does not mean confidential or prompt-injection-proof.
- Ollama is disabled by default and points only to loopback. Retrieved text/question are untrusted; exact quote validation reduces invented claims but does not establish relevance or truth. No external fetch or tool execution from the LLM.
- Compose intended to run non-root, drop capabilities, use a read-only root filesystem with a writable data volume. The default Compose setup has passed the CI recreation test.

## Residual risks / non-goals

- No per-user authentication, rate limiter, distributed locking, encryption at rest, comprehensive DoS resistance, full log retention management, backup automation or forensic integrity guarantees. Bounded imports do not prevent many repeated requests, slow uploads, or database exhaustion. The SQLite DB contains plaintext normalized messages and notes.
- Do not import secrets or real sensitive logs; no automatic redaction. No network capture, real Wazuh deployment, autonomous incident response or threat attribution.
- Rules can miss attacks and produce false positives. Duplicate cross-source observations and host-name collisions are possible. Alerts do not prove compromise. A heuristic severity is not confidence.
- The local KB is small, authored for this demo and not a live standards database. References identify related public resources; not every sentence is a quotation. Lexical matching may miss synonyms or retrieve unrelated content. Optional embeddings use local all-minilm with a heuristic similarity threshold.
- See [verification results](../STATUS.md) for tested versions and runtime coverage. Review current dependencies and scan before publishing. No claim of enterprise readiness.
