"""Bounded, read-only API queries; no arbitrary URL or filesystem parameter."""
import os
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError
import httpx

class PageQuery(BaseModel):
    model_config=ConfigDict(extra='forbid')
    limit: int=Field(default=20,ge=1,le=50,strict=True)
    offset: int=Field(default=0,ge=0,le=20000,strict=True)

class AlertQuery(PageQuery):
    status: Literal['open','investigating','resolved','dismissed']|None=None

class IncidentQuery(BaseModel):
    id: str=Field(pattern=r'^[a-f0-9]{64}$')


def _get(path, params=None):
    key = os.getenv('SENTINELOPS_VIEWER_TOKEN')
    headers = {'Authorization': 'Bearer ' + key} if key else {}
    with httpx.Client(headers=headers, base_url='http://127.0.0.1:8000',timeout=5,trust_env=False,follow_redirects=False) as client:
        with client.stream('GET',path,params=params) as r:
            r.raise_for_status()
            data=bytearray()
            for chunk in r.iter_bytes():
                data.extend(chunk)
                if len(data)>512_000: raise ValueError('response exceeds MCP limit')
    import json
    return json.loads(data)


def alerts(limit=20,offset=0,status=None):
    query=AlertQuery(limit=limit,offset=offset,status=status)
    return _get('/api/alerts',query.model_dump(exclude_none=True))


def incidents(limit=20,offset=0):
    query=PageQuery(limit=limit,offset=offset)
    return _get('/api/incidents',query.model_dump())


def assets(limit=20,offset=0):
    query=PageQuery(limit=limit,offset=offset)
    return _get('/api/assets',query.model_dump())


def incident(id):
    query=IncidentQuery(id=id)
    return _get('/api/incidents/'+query.id)
