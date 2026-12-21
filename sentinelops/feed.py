"""Read one bounded batch from an operator-configured Wazuh manager log."""
import json
import os
import stat
from sqlalchemy import text
from .ingestion import ImportRequest, MAX_BYTES, normalize
from .models import FeedPosition
from .service import ingest


def sync(session):
    path = os.getenv("SENTINELOPS_WAZUH_LOG")
    if not path:
        raise ValueError("Feed disabled")
    session.execute(text("BEGIN IMMEDIATE"))
    cursor = session.get(FeedPosition, "wazuh")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as log:
        info = os.fstat(log.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Expected regular log")
        identity = f"{info.st_dev}:{info.st_ino}"
        if cursor and cursor.identity == identity and cursor.offset <= info.st_size:
            log.seek(cursor.offset)
        rows = []
        start = log.tell()
        offset = start
        for _ in range(100):
            line = log.readline(MAX_BYTES + 1)
            if len(line) > MAX_BYTES:
                raise ValueError("Line too long")
            if not line.endswith(b"\n") or log.tell() - start > MAX_BYTES:
                break
            if line.strip():
                rows.append(json.loads(line))
            offset = log.tell()
    events = normalize(ImportRequest(format="wazuh", content=json.dumps(
        rows, ensure_ascii=False, separators=(",", ":")))) if rows else []
    session.merge(FeedPosition(name="wazuh", identity=identity, offset=offset))
    return ingest(session, events, locked=True)
