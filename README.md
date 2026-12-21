# SentinelOps

Local-first security operations intelligence platform for authorized lab data. A modular Python/FastAPI service with SQLite persistence, a React/TypeScript operator console, explainable detections, local knowledge retrieval, and an optional read-only MCP adapter.

See [verification results and remaining checks](STATUS.md). Use synthetic or authorized data on a single-operator machine. Keep the API on loopback. Role tokens are optional and disabled by default.

[Investigation and setup guide](docs/OPERATIONS.md) covers the ATT&CK timeline, PDF exports, role permissions, Wazuh log sync, supported Sigma rules and vector retrieval.

## Quick start (Docker Compose)

Requirements: Docker with Compose v2, network access for initial image/package downloads, a free local port 8000.

```bash
docker compose up --build
```

Visit http://127.0.0.1:8000. Open **Import → Load synthetic demo**. Data persists in a named Docker volume. `docker compose down` stops containers without deleting the volume. Do not publish the port externally. The [GitHub Actions check](https://github.com/sreegiri-x/SentinelOps/actions/runs/50794612528) verified startup and incident persistence across container recreation.

## Native setup (recommended for development)

CI targets Python 3.13 and Node 22.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
cd frontend
npm ci --ignore-scripts
npm run build
cd ..
python -m uvicorn sentinelops.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. For frontend development, run `npm run dev` in `frontend/` while the API runs on port 8000; visit the Vite URL. The development proxy keeps requests same-origin. For API-only operation, omit the frontend steps; `/api/health` and the REST API remain available. The OpenAPI schema is available at `/openapi.json`; interactive CDN-based Swagger UI is disabled to preserve the local-only CSP.

The frontend uses the committed lockfile. The production build works with install scripts disabled, including esbuild’s postinstall. Python core dependencies are pinned. The optional MCP SDK has additional transitive dependencies that can change. Run `python -m pip check` after installing the SDK.

## Demo walkthrough

1. Import the built-in synthetic fixture set (or POST `/api/demo`). An empty database with no custom rules receives 12 events from three lab assets and produces four alerts/incidents, as checked by automated tests.
2. Overview displays event counts by UTC day/type and alert status. Search Events for `lab-web` or `192.0.2.44`.
3. Inspect an alert for five SSH failures in five minutes. Review evidence, change status to investigating, and add a note. Export incident JSON.
4. Inspect the Assets view. Ask Knowledge “How do I investigate SSH failures?” and check the source excerpts. Try an unrelated question to see insufficient evidence.
5. Re-import the fixture set; all 12 events are duplicates and no new alerts are created.

## Ingestion formats

POST a JSON object with `format` and `content` (a string containing log text or JSON). Limit: 256,000 UTF-8 content bytes, 500 normalized records per import, 20,000 stored events. Unsupported/malformed batches fail atomically. No uploaded filename or path is accepted.

| Format | Supported subset | Extra metadata |
|---|---|---|
| `linux_auth` | OpenSSH accepted/failed password or publickey lines with conventional syslog or ISO timestamps | `year` for syslog; syslog is interpreted as UTC |
| `json` | Array of normalized event objects | Timestamp with timezone, asset, kind, message; optional IP/user/severity |
| `wazuh` | Array with timestamp, agent.name, rule.level/description/groups and optional data.srcip/srcuser | No Wazuh installation or live agent required |
| `auditor` | Linux Security Auditor JSON export: score, risk_level, results (name/status/findings) | `asset` and timezone-aware `timestamp`, absent in original exporter |

Examples are in `samples/`. This is intentionally not a complete parser for every log or Wazuh schema. Unknown Wazuh fields are ignored. Normalized events use UTC and validated IPs. Deduplication hashes canonical normalized values including source and message; it does not infer equivalence across collectors. Identical events from one source with no unique ID can collapse. No raw separate copy is retained; preserve original evidence outside this tool.

## Detection policy

- `HIGH_SOURCE_SEVERITY`: any event with normalized severity ≥70 creates an alert with that score. Wazuh 0–15 is linearly scaled; auditor FAIL=70, CRITICAL=85, WARN=50, other statuses=10. Auditor overall score is validated but not used as incident severity.
- `SSH_FAILURE_BURST`: five or more authentication failures from the same source IP to the same asset within an inclusive rolling five-minute window create an 80-point alert. One alert per asset/IP/UTC five-minute endpoint bucket; adjacent buckets can produce separate alerts. Late arrivals are evaluated by re-scanning affected groups in event-time order. Existing evidence/status stays stable instead of silently rewriting analyst decisions. Correlation spans formats but same underlying events recorded by multiple sources can inflate counts.
- Each new alert creates a linked incident. Severity is prioritization, not compromise probability. No autonomous blocking, remediation, or credential collection.

## Optional Ollama and MCP

Default knowledge mode is lexical retrieval over six curated passages with source IDs and exact excerpts; no model downloads. On native host only, after installing Ollama and pulling a model you choose, optionally run:

```bash
ollama pull qwen2.5:0.5b
# Ensure Ollama is listening on loopback (ollama serve if needed).
SENTINELOPS_OLLAMA=1 SENTINELOPS_OLLAMA_MODEL=qwen2.5:0.5b python -m uvicorn sentinelops.api:app --host 127.0.0.1 --port 8000
```

The model returns sentence numbers. The API validates the indices and assembles citations from the original passages. No logs or incident data are sent automatically; only the question and retrieved knowledge. No embedding model is required or implemented. This is deliberately extractive, not a general-purpose chatbot. Run `python scripts/check_ollama.py` in another terminal with the API running. It checks exact KB-01 sentences and abstention. Retrieval-only fallback fails this live check. The example explicitly selects the tested small model. Without a model override the default is `qwen2.5:3b`. Compose leaves Ollama off; container loopback is not host loopback.

Install optional MCP dependencies in the host virtualenv with `python -m pip install -r requirements-mcp.txt`. Start the API on host port 8000 (native or Compose) and configure a trusted MCP client to launch `python -m sentinelops.mcp_server` from the repository root, using the virtualenv interpreter. Tools: `list_alerts`, `list_incidents`, `get_incident`, `list_assets`. They accept bounded parameters and use only fixed local GET endpoints. No shell or file tools. Run `python scripts/check_mcp.py` against a running synthetic demo to check all four tools over stdio.

## Repository map

```text
sentinelops/   models, ingestion, detection, service, API, demo, knowledge, MCP
frontend/      Vite React TypeScript UI
samples/       synthetic input fixtures
knowledge/     curated local passages
tests/        automated Python checks
docs/         architecture, security, API, troubleshooting, interview guide
```

- [Architecture](docs/ARCHITECTURE.md)
- [API examples](docs/API.md)
- [Security and limitations](docs/SECURITY.md)
- [Troubleshooting and manual verification](docs/TROUBLESHOOTING.md)
- [Interview guide](docs/INTERVIEW.md)
- [Prior repository review](docs/REPOSITORY_REVIEW.md)

No commit history, performance claims or screenshots have been fabricated. Choose a license before publishing this new repository; no existing project code was copied.
