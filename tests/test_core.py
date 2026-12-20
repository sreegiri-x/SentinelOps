import json
import pytest
from sqlalchemy import select, func
from sentinelops.models import database, Event, Alert, Incident
from sentinelops.ingestion import ImportRequest, normalize
from sentinelops.service import ingest

@pytest.fixture
def db(tmp_path):
    engine, factory = database(tmp_path/'test.db')
    yield factory
    engine.dispose()


def failures(minutes=(0,1,2,3,4), asset='lab', ip='192.0.2.7'):
    return normalize(ImportRequest(format='json', content=json.dumps([dict(timestamp=f'2025-01-01T00:{m:02}:00Z', asset=asset, kind='auth_failure', ip=ip, message=f'failure {m}') for m in minutes])))


def test_ingest_duplicate_and_burst(db):
    with db() as s:
        assert ingest(s, failures()) == dict(inserted=5, duplicates=0, alerts_created=1)
        assert ingest(s, failures()) == dict(inserted=0, duplicates=5, alerts_created=0)
        alert = s.scalar(select(Alert))
        assert alert.score == 80 and len(alert.evidence)==5
        assert s.get(Incident, alert.id)


def test_late_arrival(db):
    with db() as s:
        assert ingest(s, failures((1,2,3,4)))['alerts_created']==0
        assert ingest(s, failures((0,)))['alerts_created']==1


def test_window_and_asset_isolation(db):
    with db() as s:
        assert ingest(s, failures((0,2,4,6,8)))['alerts_created']==0
        assert ingest(s, failures((0,1,2,3), asset='other'))['alerts_created']==0


def test_auth():
    rows=normalize(ImportRequest(format='linux_auth',year=2025,content='Jan  2 03:04:05 lab sshd[12]: Failed password for invalid user demo from 192.0.2.4 port 22 ssh2'))
    assert rows[0].kind=='auth_failure' and rows[0].timestamp.year==2025


def test_audit_and_wazuh(db):
    a=normalize(ImportRequest(format='auditor',asset='lab',timestamp='2025-01-01T00:00:00Z',content=json.dumps({'score':70,'risk_level':'high','results':[{'name':'SSH','status':'FAIL','findings':['Synthetic finding']}]})))
    w=normalize(ImportRequest(format='wazuh',content=json.dumps([{'timestamp':'2025-01-01T00:00:00Z','agent':{'name':'lab'},'rule':{'level':12,'description':'Synthetic rule'}}])))
    with db() as s:
        assert ingest(s,a+w)['alerts_created']==2


@pytest.mark.parametrize('content', ['[]','{}','[{}]','[{"timestamp":"2025-01-01T00:00:00","asset":"x","kind":"auth_failure","message":"x"}]'])
def test_invalid(content):
    with pytest.raises(ValueError): normalize(ImportRequest(format='json',content=content))


def test_atomic_capacity_rollback(db, monkeypatch):
    from sentinelops import service
    monkeypatch.setattr(service,'MAX_EVENTS',2)
    with db() as s:
        with pytest.raises(ValueError): ingest(s,failures((0,1,2)))
        s.rollback()
        assert s.scalar(select(func.count()).select_from(Event))==0
        assert s.scalar(select(func.count()).select_from(Alert))==0


def test_timestamp_bounds():
    with pytest.raises(ValueError):
        normalize(ImportRequest(format='json',content=json.dumps([dict(timestamp='0001-01-01T00:00:00Z',asset='lab',kind='auth_failure',message='bad time')])))


def test_two_writers_same_import(db):
    from concurrent.futures import ThreadPoolExecutor
    def run():
        with db() as s: return ingest(s,failures())
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:run(),range(2)))
    assert sum(r['inserted'] for r in results)==5
    assert sum(r['alerts_created'] for r in results)==1
