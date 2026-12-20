from pathlib import Path
from .ingestion import ImportRequest, normalize
from .service import ingest

SAMPLES=Path(__file__).resolve().parent.parent/'samples'


def load_demo(s):
    formats=[('linux_auth','auth.log',{'year':2025}),('json','events.json',{}),('wazuh','wazuh.json',{}),('auditor','auditor.json',{'asset':'lab-web','timestamp':'2025-01-07T11:00:00Z'})]
    rows=[]
    for fmt,name,params in formats:
        rows.extend(normalize(ImportRequest(format=fmt,content=(SAMPLES/name).read_text(),**params)))
    return ingest(s,rows)
