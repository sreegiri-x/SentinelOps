# SentinelOps verification · 21 December 2026

The private GitHub main branch at `469b18f` contained the implementation, Vite 6.4.6 lockfile and local verification notes. This review used isolated synthetic data.

## Results

- Python 3.12 in a virtual environment passed the original 20 tests before upgrades and all 26 after changes. Starlette warns about its legacy httpx test client adapter.
- Chromium loaded the production build, imported 12 events, opened an alert, saved an investigating status and note, and displayed KB-01 for SSH failures. No page errors occurred in this flow.
- The native API retained status, note and five SSH evidence records in the JSON report after stopping and restarting Uvicorn. Tests also cover duplicate ingestion, validation and reopening.
- Local retrieval returned cited guidance and declined unrelated questions. Simulated Ollama responses exercised exact quotes, invented text, incorrect sources, excessive size and connection failure.
- The real MCP stdio client discovered four read-only tools and read structured pages and incident evidence. Invalid IDs and excessive page sizes returned errors.
- pip-audit flagged AnyIO, certifi, MCP, pytest and Starlette in the original resolved environment. After updating pins and FastAPI, pip check passed and pip-audit reported no known vulnerabilities across 38 frozen packages. Both full and production npm audits reported zero. Recheck after dependency changes.
- TypeScript and Vite built from npm ci with lifecycle scripts disabled. Compose and workflow YAML parsed locally.

## Remaining checks

Docker and Ollama were unavailable in this workspace. Check the branch workflow for actual Docker startup, health and persistence across container recreation. Live model inference remains unverified. The browser check covered the flow above only.

Keep the service on loopback. There is no authentication, automated retention or production deployment. One alert maps to one incident. Late arrivals preserve analyst decisions. See [security limitations](docs/SECURITY.md).
