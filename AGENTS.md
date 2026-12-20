# SentinelOps engineering guide
- Defensive, authorized or synthetic data only; local-first and read-only MCP.
- Keep a modular monolith; validate and bound all external inputs; no shell or arbitrary filesystem access from APIs.
- Use deterministic detection, auditable evidence and explicit retrieval limitations.
- Run targeted tests after changes; record actual results and blockers in STATUS.md.
- Never add secrets, fabricate evidence, push or deploy without permission.

## Milestones
1. Normalize inputs, persist events/assets/alerts, implement detection and tests.
2. Deliver API and operator frontend with triage, search, incidents and reports.
3. Add local knowledge retrieval, optional Ollama and read-only MCP.
4. Harden boundaries, run full checks, package Docker, CI and documentation.
