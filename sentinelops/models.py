from sqlalchemy import ForeignKey, Index, String, Integer, Text, JSON, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
import os
from pathlib import Path

class Base(DeclarativeBase):
    pass

class Asset(Base):
    __tablename__ = 'assets'
    name: Mapped[str] = mapped_column(String(128), primary_key=True)
    first_seen: Mapped[str] = mapped_column(String(32))
    last_seen: Mapped[str] = mapped_column(String(32))

class Event(Base):
    __tablename__ = 'events'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    timestamp: Mapped[str] = mapped_column(String(32), index=True)
    asset: Mapped[str] = mapped_column(ForeignKey('assets.name'), index=True)
    source: Mapped[str] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(32))
    ip: Mapped[str | None] = mapped_column(String(45))
    user: Mapped[str | None] = mapped_column(String(128))
    message: Mapped[str] = mapped_column(Text)
    severity: Mapped[int] = mapped_column(Integer)
    __table_args__ = (Index('ix_correlation', 'asset', 'kind', 'ip', 'timestamp'),)

class Alert(Base):
    __tablename__ = 'alerts'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule: Mapped[str] = mapped_column(String(40))
    asset: Mapped[str] = mapped_column(ForeignKey('assets.name'), index=True)
    timestamp: Mapped[str] = mapped_column(String(32), index=True)
    score: Mapped[int] = mapped_column(Integer)
    explanation: Mapped[str] = mapped_column(Text)
    evidence: Mapped[list] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default='open')

class Incident(Base):
    __tablename__ = 'incidents'
    id: Mapped[str] = mapped_column(ForeignKey('alerts.id'), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default='open')
    notes: Mapped[list] = mapped_column(JSON, default=list)


def database(path=None):
    path = Path(path or os.getenv('SENTINELOPS_DB', 'data/sentinelops.db')).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine('sqlite:///' + str(path), connect_args={'timeout': 10})
    @event.listens_for(engine, 'connect')
    def configure(conn, _):
        conn.execute('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(engine)
    return engine, sessionmaker(engine, expire_on_commit=False)


def record(obj):
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns}


class Activity(Base):
    __tablename__ = 'activity'
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[str] = mapped_column(ForeignKey('incidents.id'), index=True)
    timestamp: Mapped[str]
    actor: Mapped[str]
    change: Mapped[str]


class SigmaRule(Base):
    __tablename__ = 'sigma_rules'
    key: Mapped[str] = mapped_column(primary_key=True)
    spec: Mapped[dict] = mapped_column(JSON)
    enabled: Mapped[bool] = mapped_column(default=True)


class Techniques(Base):
    __tablename__ = 'event_techniques'
    event_id: Mapped[str] = mapped_column(ForeignKey('events.id'), primary_key=True)
    ids: Mapped[list] = mapped_column(JSON)


class FeedPosition(Base):
    __tablename__ = 'feed_position'
    name: Mapped[str] = mapped_column(primary_key=True)
    identity: Mapped[str]
    offset: Mapped[int]
