import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Annotated, Literal
from ipaddress import ip_address
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

MAX_RECORDS = 500
MAX_BYTES = 256_000
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
Message = Annotated[str, StringConstraints(min_length=1, max_length=2000)]
Kind = Literal['auth_failure', 'auth_success', 'audit_finding', 'security_event']

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')

class Normalized(Strict):
    timestamp: datetime
    asset: Short
    techniques: list[str] = Field(default_factory=list, exclude=True, max_length=16)
    source: Literal['linux_auth', 'json', 'wazuh', 'auditor'] = 'json'
    kind: Kind
    ip: str | None = Field(default=None, max_length=45)
    user: Short | None = None
    message: Message
    severity: int = Field(default=0, ge=0, le=100, strict=True)

    @field_validator('timestamp')
    @classmethod
    def utc(cls, value):
        if value.tzinfo is None:
            raise ValueError('timestamp requires timezone')
        value = value.astimezone(timezone.utc)
        if not 1970 <= value.year <= 9998:
            raise ValueError("timestamp year outside supported range")
        return value

    @field_validator('ip')
    @classmethod
    def valid_ip(cls, value):
        return str(ip_address(value)) if value is not None else None

    @property
    def stamp(self):
        return self.timestamp.isoformat(timespec='microseconds')

    @property
    def fingerprint(self):
        return digest(self.model_dump(mode='json'))

class ImportRequest(Strict):
    format: Literal['json', 'linux_auth', 'wazuh', 'auditor']
    content: str = Field(min_length=1, max_length=MAX_BYTES)
    asset: Short | None = None
    timestamp: datetime | None = None
    year: int | None = Field(default=None, ge=1970, le=9998)

class AuditResult(Strict):
    name: Short
    status: Short
    findings: list[Message] = Field(max_length=100)

class AuditReport(Strict):
    score: float = Field(ge=0, le=100)
    risk_level: Short
    results: list[AuditResult] = Field(max_length=100)

AUTH = re.compile(r'(?P<date>\w{3}\s+\d{1,2}\s+\d\d:\d\d:\d\d|\S+T\S+)\s+(?P<host>\S+)\s+sshd(?:\[\d+\])?:\s+(?P<outcome>Failed|Accepted) (?:password|publickey) for (?:invalid user )?(?P<user>\S+) from (?P<ip>\S+) port \d+(?:\s+.*)?$')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()


def normalize(req: ImportRequest):
    if len(req.content.encode()) > MAX_BYTES:
        raise ValueError('import exceeds byte limit')
    output = []
    if req.format == 'linux_auth':
        for line in req.content.splitlines():
            if not line.strip():
                continue
            if len(line) > 2000:
                raise ValueError('auth line too long')
            match = AUTH.fullmatch(line)
            if not match:
                raise ValueError('unsupported SSH authentication line')
            v = match.groupdict()
            if 'T' in v['date']:
                ts = datetime.fromisoformat(v['date'])
            else:
                if req.year is None:
                    raise ValueError('syslog timestamps require year; interpreted as UTC')
                ts = datetime.strptime(f"{req.year} {v['date']}", '%Y %b %d %H:%M:%S').replace(tzinfo=timezone.utc)
            output.append(Normalized(timestamp=ts, asset=v['host'], source='linux_auth', kind='auth_failure' if v['outcome']=='Failed' else 'auth_success', ip=v['ip'], user=v['user'], message=line))
            if len(output) > MAX_RECORDS:
                raise ValueError('too many records')
    else:
        data = json.loads(req.content)
        if req.format == 'auditor':
            if req.asset is None or req.timestamp is None:
                raise ValueError('auditor requires asset and timezone-aware timestamp')
            report = AuditReport.model_validate(data)
            for result in report.results:
                status = result.status.lower()
                severity = {'fail': 70, 'failed': 70, 'critical': 85, 'warning': 50, 'warn': 50}.get(status, 10)
                for finding in result.findings:
                    output.append(Normalized(timestamp=req.timestamp, asset=req.asset, source='auditor', kind='audit_finding', message=f'{result.name} [{result.status}]: {finding}', severity=severity))
                    if len(output) > MAX_RECORDS:
                        raise ValueError('too many records')
        else:
            if not isinstance(data, list) or len(data) > MAX_RECORDS:
                raise ValueError('expected array of at most 500 records')
            for item in data:
                if req.format == 'json':
                    e = Normalized.model_validate(item)
                    if e.source != 'json' or e.techniques:
                        raise ValueError('structured JSON source must be json')
                else:
                    if not isinstance(item, dict):
                        raise ValueError('invalid Wazuh record')
                    rule, agent, info = item['rule'], item['agent'], item.get('data', {})
                    if not all(isinstance(x, dict) for x in (rule, agent, info)):
                        raise ValueError('invalid Wazuh fields')
                    level = rule['level']
                    if type(level) is not int or not 0 <= level <= 15:
                        raise ValueError('invalid Wazuh level')
                    groups = rule.get('groups', [])
                    if not isinstance(groups, list) or not all(isinstance(g, str) for g in groups):
                        raise ValueError('invalid Wazuh groups')
                    kind = 'auth_failure' if 'authentication_failed' in groups else 'auth_success' if 'authentication_success' in groups else 'security_event'
                    mitre = rule.get("mitre", {})
                    ids = mitre.get("id", []) if isinstance(mitre, dict) else []
                    if not isinstance(ids, list):
                        raise ValueError("Invalid Wazuh techniques")
                    from .sigma import TECHNIQUE
                    ids = [t for t in ids if isinstance(t, str) and TECHNIQUE.fullmatch(t)]
                    e = Normalized(techniques=ids, timestamp=item['timestamp'], asset=agent['name'], source='wazuh', kind=kind, ip=info.get('srcip'), user=info.get('srcuser'), message=rule['description'], severity=round(level*100/15))
                output.append(e)
    if not output:
        raise ValueError('no supported events')
    return output
