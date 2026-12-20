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
