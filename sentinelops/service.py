from sqlalchemy import select, func, text
from .models import Asset, Event, Techniques
from .detection import detect

MAX_EVENTS = 20_000


def ingest(session, events, locked=False):
    if not locked:
        session.execute(text('BEGIN IMMEDIATE'))
    count = session.scalar(select(func.count()).select_from(Event))
    added = []
    duplicates = 0
    for value in events:
        if session.get(Event, value.fingerprint):
            duplicates += 1
            continue
        if count + len(added) >= MAX_EVENTS:
            raise ValueError('local database event capacity reached')
        asset = session.get(Asset, value.asset)
        if asset is None:
            session.add(Asset(name=value.asset, first_seen=value.stamp, last_seen=value.stamp))
        else:
            asset.first_seen = min(asset.first_seen, value.stamp)
            asset.last_seen = max(asset.last_seen, value.stamp)
        session.flush()
        row = Event(id=value.fingerprint, **value.model_dump(exclude={'timestamp'}), timestamp=value.stamp)
        session.add(row)
        session.flush()
        if value.techniques:
            session.add(Techniques(event_id=row.id, ids=value.techniques))
        added.append(row)
    alerts = detect(session, added)
    session.commit()
    return {'inserted': len(added), 'duplicates': duplicates, 'alerts_created': alerts}
