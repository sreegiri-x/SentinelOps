from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Annotated
import json
import os
from .models import SigmaRule, Activity
from .access import roles, authorize
from .reports import enrich
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException, Query, Request, Depends
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from fastapi.exceptions import RequestValidationError
from sqlalchemy import select, func, or_, text
from sqlalchemy.exc import OperationalError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .models import database, record, Event, Alert, Asset, Incident
from .ingestion import ImportRequest, Strict, normalize, MAX_BYTES
from .service import ingest

ROOT = Path(__file__).resolve().parent.parent
Status = Literal['open', 'investigating', 'resolved', 'dismissed']
ID = Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]

class RuleInput(Strict):
    yaml: str = Field(min_length=1, max_length=8192)


class Toggle(Strict):
    enabled: bool = Field(strict=True)


class Question(Strict):
    question: str = Field(min_length=1, max_length=500)

class Triage(Strict):
    status: Status
    note: str = Field(default='', max_length=1000)


def create_app(path=None, static=True):
    @asynccontextmanager
    async def lifespan(app):
        app.state.roles = roles()
        engine, factory = database(path)
        app.state.factory = factory
        yield
        engine.dispose()

    app = FastAPI(dependencies=[Depends(authorize)], title='SentinelOps', version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        return JSONResponse({'detail':'Request validation failed'}, status_code=422)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost','127.0.0.1'] + (['testserver'] if path is not None else []))

    @app.middleware('http')
    async def safety(request, call_next):
        if request.method not in ('GET','HEAD','OPTIONS'):
            origin = request.headers.get('origin')
            if origin and origin != f'{request.url.scheme}://{request.headers.get("host")}' :
                return JSONResponse({'detail':'cross-origin writes rejected'}, 403)
            if request.headers.get('content-type','').split(';')[0].strip() != 'application/json':
                return JSONResponse({'detail':'JSON required'}, 415)
            chunks = bytearray()
            async for chunk in request.stream():
                chunks.extend(chunk)
                if len(chunks) > MAX_BYTES*2+4096:
                    return JSONResponse({'detail':'request too large'}, 413)
            # Starlette caches body for downstream request handling.
            request._body = bytes(chunks)
        response = await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
        response.headers['Cache-Control']='no-store'
        return response

    def session(request: Request):
        with request.app.state.factory() as s:
            yield s

    DB = Annotated[object, Depends(session)]
    # Avoid postponed annotations: DB is local to this app factory.
    @app.get('/api/health')
    def health(): return {'status':'ok'}

    @app.post('/api/import')
    def import_events(payload: ImportRequest, s: DB):
        try:
            return ingest(s, normalize(payload))
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
            s.rollback()
            raise HTTPException(422, 'Invalid or unsupported import, or capacity reached')
        except OperationalError:
            s.rollback()
            raise HTTPException(503, 'Database busy; retry')

    @app.post('/api/demo')
    def demo(s: DB):
        from .demo import load_demo
        return load_demo(s)

    @app.get('/api/dashboard')
    def dashboard(s: DB):
        counts = {m.__tablename__:s.scalar(select(func.count()).select_from(m)) for m in (Event, Alert, Asset, Incident)}
        counts['open_alerts']=s.scalar(select(func.count()).select_from(Alert).where(Alert.status.in_(['open','investigating'])))
        queue = s.scalars(select(Alert).where(Alert.status.in_(["open", "investigating"]))
                          .order_by(Alert.score.desc(), Alert.timestamp.desc(), Alert.id).limit(5))
        return {'queue': [record(a) for a in queue], 'counts':counts,'by_kind':dict(s.execute(select(Event.kind,func.count()).group_by(Event.kind)).all()),'by_day':dict(s.execute(select(func.substr(Event.timestamp,1,10),func.count()).group_by(func.substr(Event.timestamp,1,10)).order_by(func.substr(Event.timestamp,1,10).desc()).limit(14)).all()),'by_status':dict(s.execute(select(Alert.status,func.count()).group_by(Alert.status)).all())}

    @app.get('/api/events')
    def events(s: DB, q: str=Query('',max_length=128), limit: int=Query(50,ge=1,le=100), offset: int=Query(0,ge=0,le=20000)):
        stmt=select(Event)
        if q:
            stmt=stmt.where(or_(*(col.contains(q,autoescape=True) for col in (Event.asset, Event.message, Event.ip, Event.kind, Event.user))))
        total=s.scalar(select(func.count()).select_from(stmt.subquery()))
        return {'total':total,'items':[record(x) for x in s.scalars(stmt.order_by(Event.timestamp.desc(), Event.id).offset(offset).limit(limit))]}

    @app.get('/api/alerts')
    def alerts(s: DB, status: Status|None=None, limit: int=Query(50,ge=1,le=100), offset: int=Query(0,ge=0,le=20000)):
        stmt=select(Alert)
        if status: stmt=stmt.where(Alert.status==status)
        return {'total':s.scalar(select(func.count()).select_from(stmt.subquery())), 'items':[record(a) for a in s.scalars(stmt.order_by(Alert.score.desc(), Alert.timestamp.desc(), Alert.id).offset(offset).limit(limit))]}

    @app.get('/api/assets')
    def assets(s: DB, limit: int=Query(50,ge=1,le=100), offset: int=Query(0,ge=0,le=20000)):
        return {'total':s.scalar(select(func.count()).select_from(Asset)), 'items':[record(a) for a in s.scalars(select(Asset).order_by(Asset.name).offset(offset).limit(limit))]}

    @app.get('/api/incidents')
    def incidents(s: DB, limit: int=Query(50,ge=1,le=100), offset: int=Query(0,ge=0,le=20000)):
        return {'total':s.scalar(select(func.count()).select_from(Incident)), 'items':[{'id':i.id,'status':i.status,'asset':a.asset,'rule':a.rule,'score':a.score,'timestamp':a.timestamp} for i,a in s.execute(select(Incident,Alert).join(Alert,Alert.id==Incident.id).order_by(Alert.timestamp.desc(),Alert.id).offset(offset).limit(limit))]}

    def detail(s, aid):
        i=s.get(Incident,aid)
        if not i: raise HTTPException(404,'Incident not found')
        a=s.get(Alert,aid)
        return enrich(s, {'incident':record(i),'alert':record(a),'events':[record(e) for e in s.scalars(select(Event).where(Event.id.in_(a.evidence)).order_by(Event.timestamp,Event.id))]})

    @app.get('/api/incidents/{aid}')
    def incident(aid: ID, s: DB): return detail(s,aid)

    @app.patch('/api/incidents/{aid}')
    def triage(request: Request, aid: ID, payload: Triage, s: DB):
        s.execute(text('BEGIN IMMEDIATE'))
        i=s.get(Incident,aid)
        if not i: raise HTTPException(404,'Incident not found')
        a=s.get(Alert,aid)
        now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        actor = request.state.actor
        if i.status != payload.status:
            if s.scalar(select(func.count()).select_from(Activity).where(Activity.incident_id == aid)) >= 500:
                raise HTTPException(409, "Activity capacity reached")
            s.add(Activity(incident_id=aid, actor=actor, timestamp=now,
                           change=f"{i.status} -> {payload.status}"))
        i.status=a.status=payload.status
        if payload.note.strip():
            if len(i.notes)>=100: raise HTTPException(409,'Note capacity reached')
            i.notes=[*i.notes,{'timestamp':now,'actor':actor,'text':payload.note.strip()}]
        s.commit()
        return detail(s,aid)

    @app.get('/api/incidents/{aid}/report')
    def report(aid: ID, s: DB):
        return Response(json.dumps(detail(s,aid),indent=2),media_type='application/json',headers={'Content-Disposition':f'attachment; filename="incident-{aid[:12]}.json"'})

    @app.post('/api/knowledge')
    def knowledge(payload: Question):
        from .knowledge import answer
        return answer(payload.question)

    @app.get("/api/me")
    def me(request: Request):
        return {"role": request.state.actor, "wazuh": bool(os.getenv("SENTINELOPS_WAZUH_LOG"))}

    @app.post("/api/wazuh/sync")
    def sync_wazuh(s: DB):
        from .feed import sync
        try:
            return sync(s)
        except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
            s.rollback()
            raise HTTPException(422, "Check the configured Wazuh log, record format and capacity")
        except OperationalError:
            s.rollback()
            raise HTTPException(503, "Database busy")

    @app.get("/api/rules")
    def rules(s: DB):
        return [record(r) for r in s.scalars(select(SigmaRule).order_by(SigmaRule.key))]

    @app.post("/api/rules")
    def add_rule(payload: RuleInput, s: DB):
        from .sigma import parse, install
        import yaml
        try:
            spec = parse(payload.yaml)
            s.execute(text("BEGIN IMMEDIATE"))
            return {"key": install(s, spec)}
        except (ValueError, TypeError, KeyError, RecursionError, OverflowError, yaml.YAMLError):
            s.rollback()
            raise HTTPException(422, "Invalid or unsupported Sigma rule, or rule capacity reached")

    @app.patch("/api/rules/{key}")
    def toggle_rule(key: Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")], payload: Toggle, s: DB):
        rule = s.get(SigmaRule, key)
        if not rule:
            raise HTTPException(404, "Unknown rule")
        rule.enabled = payload.enabled
        s.commit()
        return record(rule)

    @app.get("/api/incidents/{aid}/report.pdf")
    def report_pdf(aid: ID, s: DB):
        from .reports import pdf
        return Response(pdf(detail(s, aid)), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="incident-{aid[:12]}.pdf"'})

    if static and (ROOT/'frontend/dist/index.html').is_file():
        app.mount('/', StaticFiles(directory=ROOT/'frontend/dist',html=True),name='frontend')
    return app

app=create_app()
