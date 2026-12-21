import pytest
from fastapi.testclient import TestClient
from sentinelops.api import create_app

@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path/'api.db',static=False)) as c:
        yield c


def test_vertical_slice(client):
    r=client.post('/api/demo',json={})
    assert r.status_code==200, r.text
    assert r.json()=={'inserted':12,'duplicates':0,'alerts_created':4}
    assert client.post('/api/demo',json={}).json()['duplicates']==12
    assert client.get('/api/dashboard').json()['counts']['assets']==3
    assert client.get('/api/events',params={'q':'lab-web','limit':2}).json()['total']==8
    assert client.get('/api/events',params={'q':"%' OR 1=1 --"}).json()['total']==0
    a=client.get('/api/alerts').json()['items'][0]
    path='/api/incidents/'+a['id']
    assert client.get(path).json()['events']
    assert client.patch(path,json={'status':'investigating','note':'<script>test</script>'}).json()['incident']['notes'][0]['text']=='<script>test</script>'
    assert client.get('/api/alerts',params={'status':'investigating'}).json()['total']==1
    assert 'attachment' in client.get(path+'/report').headers['content-disposition']


def test_boundaries(client):
    assert client.post('/api/import',json={'format':'json','content':'[]'}).status_code==422
    assert client.post('/api/demo',json={},headers={'Origin':'https://other.example'}).status_code==403
    assert client.post('/api/demo',content='x').status_code==415
    assert client.post('/api/import',json={'format':'json','content':'x'*530000}).status_code==413
    assert client.get('/api/events?limit=101').status_code==422
    assert client.get('/api/incidents/not-a-hash').status_code==422
    assert client.get('/api/health',headers={'Host':'evil.example'}).status_code==400


def test_validation_does_not_echo_raw_payload(client):
    r=client.post('/api/import',json={'format':'secret-marker','content':'private-marker'})
    assert r.status_code==422
    assert 'secret-marker' not in r.text and 'private-marker' not in r.text


def test_malformed_wazuh(client):
    r=client.post('/api/import',json={'format':'wazuh','content':'[{"rule": [], "agent": {}}]'})
    assert r.status_code==422
    assert client.get('/api/dashboard').json()['counts']['events']==0


def test_triage_survives_restart_and_reimport(tmp_path):
    db = tmp_path / "restart.db"
    with TestClient(create_app(db, static=False)) as c:
        c.post("/api/demo", json={}).raise_for_status()
        alerts = c.get("/api/alerts").json()["items"]
        burst = next(row for row in alerts if row["rule"] == "SSH_FAILURE_BURST")
        path = "/api/incidents/" + burst["id"]
        original = c.get(path).json()["events"]
        assert len(original) == 5
        c.patch(path, json={"status": "investigating", "note": " Review logins "}).raise_for_status()
        assert c.patch(path, json={"status": "resolved", "note": "x"*1001}).status_code == 422

    with TestClient(create_app(db, static=False)) as c:
        assert c.post("/api/demo", json={}).json()["duplicates"] == 12
        report = c.get(path + "/report").json()
        assert report["events"] == original
        assert report["alert"]["status"] == report["incident"]["status"] == "investigating"
        assert [n["text"] for n in report["incident"]["notes"]] == ["Review logins"]
        for status in ("resolved", "open", "dismissed"):
            detail = c.patch(path, json={"status": status}).json()
            assert detail["incident"]["notes"] == report["incident"]["notes"]
            assert detail["alert"]["status"] == detail["incident"]["status"] == status
            expected = 4 if status == "open" else 3
            assert c.get("/api/dashboard").json()["counts"]["open_alerts"] == expected


def test_priority_queue_tracks_triage(client):
    assert client.get("/api/dashboard").json()["queue"] == []
    client.post("/api/demo", json={}).raise_for_status()
    queue = client.get("/api/dashboard").json()["queue"]
    assert len(queue) == 4
    assert [a["score"] for a in queue] == sorted((a["score"] for a in queue), reverse=True)
    path = "/api/incidents/" + queue[0]["id"]
    client.patch(path, json={"status": "resolved"}).raise_for_status()
    assert client.get("/api/dashboard").json()["queue"] == queue[1:]
