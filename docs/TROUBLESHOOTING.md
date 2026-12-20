# Troubleshooting and acceptance checklist

| Symptom | Action |
|---|---|
| npm DNS or network failure | Check internet/registry reachability. Run `npm install` inside frontend, then `npm run build`; keep the generated package-lock.json. |
| API works but root is 404 | Build frontend/dist before starting the API; restart after building. Or use Vite dev mode. |
| 403 on import | Use the same loopback origin; do not open a local HTML file or use cross-origin JS. |
| 400 invalid host | Use localhost or 127.0.0.1; do not loosen host rules to expose publicly. |
| 422 import | Verify schema, byte/record limits, UTC year or timezone and IP. Original auditor reports require asset/time metadata. |
| 503 database busy | Retry; use one API worker. Stop other writers. |
| Docker data permission error | Verify named volume ownership and container uid 10001; do not delete an existing data volume without backup. |
| Knowledge retrieval-only | Default is expected. If enabled, ensure native Ollama is running on loopback with the configured model; invalid model output falls back. |
| MCP connection error | API must be reachable at host port 8000; install SDK in same virtualenv, run from repo root. |

## Manual verification before portfolio publication

- [ ] Fresh Python 3.13 environment: install requirements, run pytest, verify `pip check` in that environment.
- [ ] Run `npm install`, commit authentic generated lockfile, run `npm ci` and `npm run build`. Open UI and verify all tabs, search/filter/pagination, evidence, status, notes, report download, loading/empty/error states, keyboard navigation, narrow-width layout and a literal `<script>` note rendered as text.
- [ ] On an empty demo database, verify 12 events, 3 assets, 4 alerts/incidents and repeat import with no duplicates inserted. Capture actual screenshots after this verification (no screenshots included in this delivery).
- [ ] Run `docker compose config`, `docker compose up --build`, verify health and persistence across restart, inspect that only loopback is published. Stop with `docker compose down`.
- [ ] Install MCP SDK. With the API running and synthetic demo loaded, run `python scripts/check_mcp.py` for the SDK smoke test. Connect a trusted stdio client with virtualenv Python and module `sentinelops.mcp_server`. List tools; test alerts, incident detail, assets, invalid IDs and oversized pages. Confirm no write/command/filesystem tools. Use only synthetic data.
- [ ] Optional Ollama: verify retrieval-only with model off, grounded extractive response with model on, fallback when stopped. Measure actual memory and latency on the Ryzen laptop if documenting performance.
- [ ] Run dependency audit with current vulnerability data; inspect GitHub Actions run after you explicitly choose to publish. Verify no real logs, secrets, build artifacts, database or virtualenv are tracked. Select a repository license.
