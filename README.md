# SentinelOps

**A local security operations lab for investigating alerts from ingestion to incident report.**

[![Checks](https://github.com/sreegiri-x/SentinelOps/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/sreegiri-x/SentinelOps/actions/workflows/ci.yml)
[Releases](https://github.com/sreegiri-x/SentinelOps/releases) · [Architecture](docs/ARCHITECTURE.md) · [Operations](docs/OPERATIONS.md) · [API](docs/API.md) · [Security](docs/SECURITY.md)

![SentinelOps dashboard with event volume, alert status and a ranked investigation queue](docs/screenshots/overview.png)

*Running application with expanded synthetic lab data. Counts in the bundled demo are smaller.*

## Investigate an alert

1. Start the service below and choose **Import → Load synthetic demo**. A fresh database with no custom rules receives 12 events across three assets and produces four incidents.
2. Open **Overview → SSH failure burst → Inspect**. Compare the five events in the timeline with the possible T1110 mapping. Check IPs and accounts before drawing conclusions.
3. Mark the case **investigating**, record a note and export the evidence. Resolve it to download a PDF. Import the demo again to confirm deduplication.

<details>
<summary>View the incident timeline and triage controls</summary>

![Incident investigation with an ATT&CK mapping, SSH evidence and analyst notes](docs/screenshots/incident.png)
</details>

## Architecture

```mermaid
flowchart TD
    A[Log imports] --> B[Normalize and deduplicate]
    W[Wazuh alerts.json] --> B
    B --> C[Built-in and Sigma rules]
    C --> D[(SQLite)]
    D <--> E[FastAPI]
    E <--> F[React console]
    E --> G[Read-only MCP]
    E --> H[PDF and JSON]
    E <--> I[Knowledge retrieval]
    I <--> J[Optional local Ollama]
```

The dashboard ranks active alerts by score and event time. Detection runs without an LLM. Optional local embeddings and sentence selection support cited answers over a curated knowledge base.

**Local use only.** The default configuration grants full access to local callers. Keep the service on loopback and [configure role tokens](docs/OPERATIONS.md) before sharing access. Use synthetic or authorized data.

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

## Verification and limits

Run `python -m pytest -q` with development dependencies installed. The [workflow](.github/workflows/ci.yml) also checks the production build, Docker persistence, role permissions, a mounted synthetic Wazuh feed, MCP and package audits. Live Ollama checks run separately.

See [test evidence](STATUS.md), [supported Sigma syntax and Wazuh setup](docs/OPERATIONS.md), and [troubleshooting](docs/TROUBLESHOOTING.md). The lab has no production deployment or live enterprise validation.
