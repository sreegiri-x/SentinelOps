"""CI only. Read the synthetic Wazuh log mounted in the authenticated container."""
import os
from pathlib import Path
import httpx


def main():
    admin = {"Authorization": "Bearer " + os.environ["SENTINELOPS_ADMIN_TOKEN"]}
    viewer = {"Authorization": "Bearer " + os.environ["SENTINELOPS_VIEWER_TOKEN"]}
    with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False) as client:
        assert client.get("/api/me").status_code == 401
        assert client.post("/api/wazuh/sync", headers=viewer, json={}).status_code == 403
        raw = Path("samples/sigma.yml").read_text().replace("linux_auth", "wazuh").replace(
            "auth_success", "auth_failure")
        client.post("/api/rules", headers=admin, json={"yaml": raw}).raise_for_status()
        result = client.post("/api/wazuh/sync", headers=admin, json={}).raise_for_status().json()
        assert result["inserted"] == 2 and result["alerts_created"] == 2, result
        assert client.post("/api/wazuh/sync", headers=admin, json={}).json()["inserted"] == 0
        alerts = client.get("/api/alerts", headers=viewer).json()["items"]
        found = next(a for a in alerts if a["rule"].startswith("SIGMA_"))
        path = "/api/incidents/" + found["id"]
        assert client.get(path, headers=viewer).json()["timeline"]
        assert client.get(path + "/report.pdf", headers=viewer).content.startswith(b"%PDF")
        print("Authenticated Wazuh, Sigma and PDF checks passed")


if __name__ == "__main__":
    main()
