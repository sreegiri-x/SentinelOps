import json
import secrets
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sentinelops.api import create_app
from sentinelops import vectors, knowledge


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "lab.db", static=False)) as c:
        yield c


def test_access(tmp_path, monkeypatch):
    headers = {}
    for role in ["viewer", "analyst", "admin"]:
        token = secrets.token_hex(32)
        monkeypatch.setenv("SENTINELOPS_" + role.upper() + "_TOKEN", token)
        headers[role] = {"Authorization": "Bearer " + token}
    with TestClient(create_app(tmp_path / "api.db", False)) as c:
        assert c.get("/api/health").status_code == 200
        assert c.get("/api/me").status_code == 401
        assert c.get("/api/events", headers={"Authorization": "Bearer invalid"}).status_code == 401
        assert c.post("/api/demo", json={}, headers=headers["viewer"]).status_code == 403
        c.post("/api/demo", json={}, headers=headers["analyst"]).raise_for_status()
        case = c.get("/api/alerts", headers=headers["viewer"]).json()["items"][0]["id"]
        path = "/api/incidents/" + case
        assert c.get(path + "/report.pdf").status_code == 401
        assert c.get(path + "/report").status_code == 401
        for role in ["analyst", "viewer"]:
            for route in ("/api/rules", "/api/wazuh/sync"):
                assert c.post(route, json={}, headers=headers[role]).status_code == 403
        patch = {"status": "investigating", "note": "review"}
        assert c.patch(path, json=patch, headers=headers["viewer"]).status_code == 403
        result = c.patch(path, json=patch, headers=headers["analyst"]).json()
        assert result["timeline"][-1]["detail"] == "analyst"
        assert c.get("/api/me", headers=headers["admin"]).json()["role"] == "admin"


@pytest.mark.parametrize("config", ["missing", "duplicate", "weak"])
def test_fail_closed(config, monkeypatch, tmp_path):
    monkeypatch.setenv("SENTINELOPS_REQUIRE_AUTH", "1")
    if config == "duplicate":
        key = secrets.token_hex(32)
        for role in ["ADMIN", "VIEWER"]:
            monkeypatch.setenv(f"SENTINELOPS_{role}_TOKEN", key)
    if config == "weak":
        monkeypatch.setenv("SENTINELOPS_ADMIN_TOKEN", "short")
    with pytest.raises(ValueError), TestClient(create_app(tmp_path / "bad.db")):
        pass


def test_timeline_and_pdf(client):
    client.post("/api/demo", json={}).raise_for_status()
    alerts = client.get("/api/alerts").json()["items"]
    for a in alerts:
        path = "/api/incidents/" + a["id"]
        data = client.get(path).json()
        if a["rule"] == "SSH_FAILURE_BURST":
            assert data["techniques"][0]["id"] == "T1110"
            assert len(data["timeline"]) == 6
        else:
            assert not data["techniques"]
        for _ in range(3):
            client.patch(path, json={"status": "resolved", "note": "λ"*1000}).raise_for_status()
        items = client.get(path + "/report").json()["timeline"]
        assert [i["time"] for i in items] == sorted(i["time"] for i in items)
        assert sum(i["category"] == "Status" for i in items) == 1
        pdf = client.get(path + "/report.pdf")
        assert pdf.content.startswith(b"%PDF") and pdf.content.rstrip().endswith(b"%%EOF")
        assert pdf.headers["content-type"] == "application/pdf"
        assert "attachment" in pdf.headers["content-disposition"]


def test_rule_lifecycle(client):
    raw = Path("samples/sigma.yml").read_text()
    rule = client.post("/api/rules", json={"yaml": raw}).json()["key"]
    assert client.post("/api/rules", json={"yaml": raw}).json()["key"] == rule
    assert len(client.get("/api/rules").json()) == 1
    assert client.post("/api/demo", json={}).json()["alerts_created"] == 5
    assert client.post("/api/demo", json={}).json()["alerts_created"] == 0
    client.patch("/api/rules/" + rule, json={"enabled": False}).raise_for_status()
    log = Path("samples/auth.log").read_text().splitlines()[-1]
    result = client.post("/api/import", json={"format":"linux_auth","year":2026,"content":log})
    assert result.json()["alerts_created"] == 0
    assert len([a for a in client.get("/api/alerts").json()["items"]
                if a["rule"].startswith("SIGMA_")]) == 1


@pytest.mark.parametrize("bad", [
    "message|re: foo", "message: '*'", "unknown: 1", "source: &unsafe linux_auth",
    "kind: auth_success\n    kind: auth_failure", "message: !!str abc", "severity: true",
    "message: []", "kind: {nested: true}"
])
def test_invalid_sigma(client, bad):
    raw = Path("samples/sigma.yml").read_text().replace("kind: auth_success", bad)
    assert client.post("/api/rules", json={"yaml": raw}).status_code == 422
    assert client.get("/api/rules").json() == []


def test_wazuh_rotation_and_sigma(tmp_path, monkeypatch, client):
    path = tmp_path / "alerts.json"
    monkeypatch.setenv("SENTINELOPS_WAZUH_LOG", str(path))
    raw = Path("samples/sigma.yml").read_text().replace(
        "kind: auth_success", "message|contains: [SYNTHETIC, test]").replace("linux_auth", "wazuh")
    client.post("/api/rules", json={"yaml": raw}).raise_for_status()
    def sync():
        return client.post("/api/wazuh/sync", json={})
    assert sync().status_code == 422
    first, second = json.loads(Path("samples/wazuh.json").read_text())
    first["rule"]["mitre"] = {"id": ["T1110.001", "invalid"]}
    path.write_text(json.dumps(first) + "\n" + json.dumps(second))
    assert sync().json()["alerts_created"] == 2
    assert sync().json()["inserted"] == 0
    with path.open("a") as f:
        f.write("\n")
    assert sync().json()["inserted"] == 1
    aid = client.get("/api/alerts").json()["items"][0]["id"]
    mappings = client.get("/api/incidents/" + aid).json()["techniques"]
    assert [m["id"] for m in mappings] == ["T1110.001"]
    path.rename(tmp_path / "old")
    path.write_text(json.dumps(first) + "\n")
    assert sync().json()["duplicates"] == 1
    second["agent"]["name"] = "lab-new"
    with path.open("a") as f:
        f.write(json.dumps(second) + "\n{bad}\n")
    assert sync().status_code == 422
    assert sync().status_code == 422
    assert client.get("/api/events").json()["total"] == 2


def test_vector_only_and_fallback(monkeypatch):
    monkeypatch.setenv("SENTINELOPS_VECTORS", "1")
    monkeypatch.setenv("SENTINELOPS_OLLAMA", "0")
    vectors.index.cache_clear()
    def embed(texts):
        return [[1, 0]] + [[0, 1]]*(len(texts)-1)
    monkeypatch.setattr(vectors, "embeddings", embed)
    result = knowledge.answer("Repeated unsuccessful attempts")
    assert result["sources"][0]["cosine"] == 1
    def fail(_):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr(vectors, "embeddings", fail)
    result = knowledge.answer("SSH failures")
    assert "unavailable" in result["retrieval"] and result["sources"]
    vectors.index.cache_clear()
