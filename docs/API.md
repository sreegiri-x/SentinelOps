# API examples

Start the native API or Compose first. All requests below use loopback. Curl examples assume a POSIX shell. All data is synthetic.

```bash
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8000/api/demo
curl -fsS http://127.0.0.1:8000/api/dashboard
curl -fsS 'http://127.0.0.1:8000/api/events?q=lab-web&limit=10&offset=0'
curl -fsS 'http://127.0.0.1:8000/api/alerts?status=open'
curl -fsS http://127.0.0.1:8000/api/assets
curl -fsS http://127.0.0.1:8000/api/incidents
```

Use a returned incident ID (64 lowercase hexadecimal characters):

```bash
ID='<returned incident ID>'
curl -fsS "http://127.0.0.1:8000/api/incidents/$ID"
curl -fsS -X PATCH -H 'Content-Type: application/json' \
  -d '{"status":"investigating","note":"Synthetic lab review started"}' \
  "http://127.0.0.1:8000/api/incidents/$ID"
curl -fsS "http://127.0.0.1:8000/api/incidents/$ID/report" -o incident-report.json
```

Import a fixture without server-side paths: the local Python command reads the file and encodes its contents into the HTTP payload.

```bash
python -c 'import json; print(json.dumps({"format":"linux_auth","year":2025,"content":open("samples/auth.log").read()}))' | curl -fsS -H 'Content-Type: application/json' --data-binary @- http://127.0.0.1:8000/api/import
curl -fsS -H 'Content-Type: application/json' -d '{"question":"How do I investigate SSH failures?"}' http://127.0.0.1:8000/api/knowledge
```

| Endpoint | Method | Notes |
|---|---|---|
| `/api/health` | GET | Process health, not external dependency status |
| `/api/demo` | POST | JSON body `{}`; synthetic fixed data |
| `/api/import` | POST | format/content and optional metadata |
| `/api/dashboard` | GET | Counts and most recent 14 observed days |
| `/api/events` | GET | Literal substring q (128 chars), limit/offset |
| `/api/alerts` | GET | Optional status, limit/offset |
| `/api/assets` | GET | limit/offset |
| `/api/incidents` | GET | limit/offset |
| `/api/incidents/{id}` | GET/PATCH | Read evidence or update status/append note |
| `/api/incidents/{id}/report` | GET | JSON download |
| `/api/knowledge` | POST | question ≤500 characters |

List page limits 1–100, offset 0–20,000. MCP pages 1–50. HTTP 422 indicates malformed/unsupported requests or capacity; 413 body too large; 403 cross-origin write; 415 wrong media type; 404 unknown valid ID; 409 full note list; 503 import database busy. OpenAPI JSON at `/openapi.json`.
