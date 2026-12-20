# Security and deployment limitations

**Educational / authorized use only.** The default service is local-only (native loopback; Compose publishes loopback only). The Docker service listens inside its container on all interfaces for port mapping; other containers on that network may reach it. Do not expose it via reverse proxy, tunnel, LAN port binding or public hosting. No auth, RBAC, TLS, account separation, audit-grade chain of custody or hardened secret storage is implemented. Any trusted local process or user with network access to the API can read or modify data.

## Controls implemented

- Typed, bounded imports; fixed formats; timezone/IP validation; input size caps; whole-batch rollback; generic validation error messages; event and note capacity limits.
- SQLite parameter binding via SQLAlchemy; literal substring search escapes LIKE wildcard characters. No arbitrary SQL, shell, file paths or URLs in the HTTP/MCP interface. Demo and KB paths are fixed internally.
- Host checks, same-origin write checks, JSON-only writes, no CORS, no sniffing, restrictive CSP, no caching. The UI renders logs and notes as React text, not raw HTML. UI escaping has not been browser-tested. Origin checks do not authenticate local callers.
- MCP uses stdio with fixed loopback GET URLs, limited query parameters and bounded response bytes. A client may forward returned content to its own model/provider; configure only a trusted client, and use synthetic data when testing. Read-only does not mean confidential or prompt-injection-proof.
- Ollama is disabled by default and points only to loopback. Retrieved text/question are untrusted; exact quote validation reduces invented claims but does not establish relevance or truth. No external fetch or tool execution from the LLM.
- Compose intended to run non-root, drop capabilities, use a read-only root filesystem with a writable data volume. Not yet runtime verified.

## Residual risks / non-goals

- No authentication, rate limiter, distributed locking, encryption at rest, comprehensive DoS resistance, full log retention management, backup automation or forensic integrity guarantees. Bounded imports do not prevent many repeated requests, slow uploads, or database exhaustion. The SQLite DB contains plaintext normalized messages and notes.
- Do not import secrets or real sensitive logs; no automatic redaction. No network capture, real Wazuh deployment, autonomous incident response or threat attribution.
- Rules can miss attacks and produce false positives. Duplicate cross-source observations and host-name collisions are possible. Alerts do not prove compromise. A heuristic severity is not confidence.
- The local KB is small, authored for this demo and not a live standards database. References identify related public resources; not every sentence is a quotation. Lexical matching may miss synonyms or retrieve unrelated content. No embedding search is implemented.
- Browser build, Docker runtime, SDK transport, Ollama inference, dependency vulnerability scan, and fresh installation remain unverified. Review current dependencies and scan before publishing. No claim of enterprise readiness.
