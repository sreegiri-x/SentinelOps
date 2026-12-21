"""Conservative Sigma subset for SentinelOps normalized events."""
import re
import yaml
from sqlalchemy import select
from .ingestion import digest
from .models import SigmaRule

FIELDS = {"source", "kind", "asset", "ip", "user", "message", "severity"}
LEVELS = {"informational": 10, "low": 25, "medium": 50, "high": 80, "critical": 95}
TECHNIQUE = re.compile(r"T[0-9]{4}(?:\.[0-9]{3})?")


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep)
        if len(mapping) != len(node.value):
            raise ValueError("Duplicate keys")
        return mapping


def parse(raw):
    depth = 0
    for event in yaml.parse(raw, Loader=UniqueLoader):
        if getattr(event, "anchor", None) or getattr(event, "tag", None):
            raise ValueError("No aliases or tags")
        depth += isinstance(event, yaml.events.CollectionStartEvent)
        depth -= isinstance(event, yaml.events.CollectionEndEvent)
        if depth > 6:
            raise ValueError("Too deeply nested")
    doc = yaml.load(raw, Loader=UniqueLoader)
    if not isinstance(doc, dict) or set(doc) - {
        "title", "id", "description", "author", "status", "references", "tags",
        "falsepositives", "date", "logsource", "detection", "level"
    }:
        raise ValueError("Unsupported metadata")
    title = doc["title"]
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120:
        raise ValueError("Invalid title")
    if doc["logsource"] != {"product": "sentinelops"}:
        raise ValueError("Use product sentinelops")
    detection = doc["detection"]
    if set(detection) != {"selection", "condition"} or detection["condition"] != "selection":
        raise ValueError("Only condition selection is supported")
    selection = detection["selection"]
    if not isinstance(selection, dict) or not 1 <= len(selection) <= 12:
        raise ValueError("Invalid selection")
    tests = []
    for key, values in selection.items():
        if not isinstance(key, str):
            raise ValueError("Invalid field")
        field, sep, op = key.partition("|")
        if field not in FIELDS or (sep and op not in {"contains", "startswith", "endswith"}):
            raise ValueError("Unsupported field or modifier")
        values = values if isinstance(values, list) else [values]
        if not 1 <= len(values) <= 16:
            raise ValueError("Invalid alternatives")
        for value in values:
            if field == "severity":
                if op or type(value) is not int or not 0 <= value <= 100:
                    raise ValueError("Invalid severity")
            elif not isinstance(value, str) or not 1 <= len(value) <= 160 or any(c in value for c in "*?"):
                raise ValueError("Use literal strings")
        tests.append([field, op, values])
    tags = doc.get("tags", [])
    if not isinstance(tags, list) or len(tags) > 16 or not all(isinstance(t, str) for t in tags):
        raise ValueError("Invalid tags")
    ids = [t[7:].upper() for t in tags if t.lower().startswith("attack.") and TECHNIQUE.fullmatch(t[7:].upper())]
    return {"title": title, "tests": tests, "score": LEVELS[doc.get("level", "medium")], "ids": ids}


def matches(event, spec):
    for field, op, values in spec["tests"]:
        actual = getattr(event, field)
        if actual is None:
            return False
        if field == "severity":
            if actual not in values:
                return False
            continue
        text = actual.casefold()
        compare = {"": text.__eq__, "contains": text.__contains__,
                   "startswith": text.startswith, "endswith": text.endswith}[op]
        if not any(compare(v.casefold()) for v in values):
            return False
    return True


def install(session, spec):
    key = digest(spec)[:32]
    row = session.get(SigmaRule, key)
    if row:
        row.enabled = True
    else:
        if len(session.scalars(select(SigmaRule.key)).all()) >= 32:
            raise ValueError("Rule capacity")
        session.add(SigmaRule(key=key, spec=spec))
    session.commit()
    return key
