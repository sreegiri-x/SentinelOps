from datetime import datetime, timedelta
from sqlalchemy import select
from .models import Event, Alert, Incident
from .ingestion import digest

WINDOW = timedelta(minutes=5)
THRESHOLD = 5


def create_alert(session, rule, event, score, explanation, evidence, key):
    aid = digest([rule, key])
    if session.get(Alert, aid) is not None:
        return False
    session.add(Alert(id=aid, rule=rule, asset=event.asset, timestamp=event.timestamp, score=score, explanation=explanation, evidence=evidence, status='open'))
    session.flush()
    session.add(Incident(id=aid, status='open', notes=[]))
    return True


def detect(session, inserted):
    created = 0
    from .models import SigmaRule
    from .sigma import matches
    rules = session.scalars(select(SigmaRule).where(SigmaRule.enabled)).all()
    groups = set()
    for event in sorted(inserted, key=lambda e: (e.timestamp, e.id)):
        for rule in rules:
            if matches(event, rule.spec):
                created += create_alert(session, "SIGMA_" + rule.key, event, rule.spec["score"],
                                        rule.spec["title"], [event.id], event.id)
        if event.severity >= 70:
            created += create_alert(session, 'HIGH_SOURCE_SEVERITY', event, event.severity, f'Source severity {event.severity}/100 meets threshold 70; verify source context.', [event.id], event.id)
        if event.kind == 'auth_failure' and event.ip:
            groups.add((event.asset, event.ip))
    for asset, ip in sorted(groups):
        rows = session.scalars(select(Event).where(Event.asset==asset, Event.ip==ip, Event.kind=='auth_failure').order_by(Event.timestamp, Event.id)).all()
        left = 0
        seen_buckets = set()
        for right, end in enumerate(rows):
            t = datetime.fromisoformat(end.timestamp)
            while datetime.fromisoformat(rows[left].timestamp) < t-WINDOW:
                left += 1
            bucket = int(t.timestamp()) // 300
            if right-left+1 >= THRESHOLD and bucket not in seen_buckets:
                seen_buckets.add(bucket)
                evidence = [row.id for row in rows[left:left+THRESHOLD]]
                created += create_alert(session, 'SSH_FAILURE_BURST', end, 80, 'At least five authentication failures from the same IP on this asset within five minutes. Investigate; not proof of compromise.', evidence, [asset, ip, bucket])
    return created
