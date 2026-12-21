# Investigation workflow

Start with an empty synthetic database. Install the example in **Rules** before loading the demo. The demo then produces five alerts, including one matching SSH sign-in. Without custom rules it produces four. Inspect the SSH burst and filter the timeline to see the five events. Expand an entry to see the source and identifier. Change the status, add a note and resolve it. The browser offers a PDF automatically on resolution. You can export the current PDF or JSON at any time.

The SSH burst suggests [T1110](https://attack.mitre.org/techniques/T1110/). Treat that as a hypothesis. Wazuh technique IDs and Sigma tags are source assertions. An alert based solely on severity has no automatic technique. Old incidents retain their notes. Status history begins with changes made after this upgrade. Detection timestamps represent event time. PDF text escapes unsupported characters. Preserve the JSON for original normalized text. Both exports contain sensitive evidence.

## Role tokens

By default a single local operator has full access. To enforce authentication, export these variables in the shell that starts Uvicorn or Compose. Save generated tokens in a password manager before ending the shell. Rotating them requires restarting or recreating the API. Do not commit them, put them in Vite variables, or share Compose configuration output.

```bash
export SENTINELOPS_REQUIRE_AUTH=1
export SENTINELOPS_ADMIN_TOKEN="$(openssl rand -hex 32)"
export SENTINELOPS_ANALYST_TOKEN="$(openssl rand -hex 32)"
export SENTINELOPS_VIEWER_TOKEN="$(openssl rand -hex 32)"
docker compose up --build
```

| Role | Capabilities |
|---|---|
| Viewer | Read evidence and rules, export reports, ask Knowledge |
| Analyst | Viewer permissions plus imports, demo and triage |
| Admin | Analyst permissions plus rule installation, rule toggles and Wazuh sync |

Use the role token in the login screen or send an Authorization header with the Bearer scheme. The UI keeps it in memory until sign-out or refresh. The health check and static shell are public. Provide the MCP process only the viewer token via its environment. Tokens identify roles, not people. Keep the service on loopback. The API has no TLS or per-user accounts. All roles can read potentially sensitive incident data. Anyone who controls the host or container configuration can access credentials.

## Wazuh manager feed

Use an authorized manager with newline-delimited JSON alerts. For native operation export `SENTINELOPS_WAZUH_LOG=/var/ossec/logs/alerts/alerts.json` before launching. For Compose, set `WAZUH_ALERTS_DIR` to a dedicated readable alerts directory containing alerts.json. The container runs as UID 10001. Grant only the necessary read access. Avoid mounting other manager data.

```bash
docker compose -f compose.yaml -f compose.wazuh.yaml up --build
```

Open **Rules** to sync once or poll every 15 seconds while the tab remains open. The admin endpoint POST `/api/wazuh/sync` takes an empty JSON object. The server chooses the file. It processes at most 100 lines and 256,000 bytes per batch. The SQLite cursor commits with ingestion. Incomplete lines wait for the next request. Malformed batches halt polling without advancing. Correct the upstream feed or provide a clean authorized copy. On file replacement or observed truncation it starts at the beginning. Unread data rotated away between polls can be missed. Use a dedicated database per feed. This connector reads a file, with no manager API or indexer credentials.

## Sigma profile

Use [the example](../samples/sigma.yml) with the normalized product `sentinelops`. POST `/api/rules` with a yaml string, GET the same endpoint to list rules, and PATCH `/api/rules/{key}` with an enabled boolean. Up to 32 distinct definitions including disabled rules are stored. Rules apply only to newly inserted events. Existing incidents remain unchanged. One incident is created per rule and matched event. A matching built-in detection can also fire.

Supports one named selection, condition selection, AND across fields and OR within value lists. Use source, kind, ip, asset, user, message or integer severity. String operations include literal equality, contains, startswith and endswith, ignoring case. Levels map to 10, 25, 50, 80 and 95 for informational through critical. Optional attack.tNNNN tags supply context. Unsupported conditions, regex, wildcards, aliases and complex correlations are rejected. This is a restricted subset of the [Sigma specification](https://sigmahq.io/sigma-specification/specification/sigma-rules-specification.html).

## Vector retrieval

For the native API, run Ollama on loopback. Enable embeddings separately from generation.

```bash
ollama pull all-minilm
ollama pull qwen2.5:0.5b
export SENTINELOPS_VECTORS=1 SENTINELOPS_OLLAMA=1 SENTINELOPS_OLLAMA_MODEL=qwen2.5:0.5b
python -m uvicorn sentinelops.api:app --host 127.0.0.1 --port 8000
```

The six curated passages are embedded in memory via /api/embed. Each question is embedded separately. Cosine candidates at or above 0.42 compete with lexical matches, which get a 0.20 ranking boost. Up to three passages are returned. These heuristic thresholds are uncalibrated. Similarity does not establish factual accuracy. Ollama selects sentence numbers and the application reconstructs the citations. If embeddings fail the response displays lexical fallback. If generation fails the app displays retrieved passages. No model runs inside the default Compose service.
