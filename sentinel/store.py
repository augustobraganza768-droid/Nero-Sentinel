from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import Boolean, Index, Integer, String, UniqueConstraint, create_engine, event, select, delete, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session
from .probe import Result, synthetic

class Base(DeclarativeBase):
    pass

class Check(Base):
    __tablename__ = "checks"
    id: Mapped[int] = mapped_column(primary_key=True)
    monitor_id: Mapped[str] = mapped_column(String(32), nullable=False)
    observed_at: Mapped[int] = mapped_column(Integer, nullable=False)
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    status_code: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(80))
    __table_args__ = (UniqueConstraint("monitor_id", "observed_at"), Index("ix_checks_time", "observed_at"))

class Incident(Base):
    __tablename__ = "incidents"
    id: Mapped[int] = mapped_column(primary_key=True)
    monitor_id: Mapped[str] = mapped_column(String(32), index=True)
    opened_at: Mapped[int] = mapped_column(Integer)
    resolved_at: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(80))

def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat() if ts is not None else None

def check_json(c):
    return {"at": iso(c.observed_at), "ok": c.ok, "latency_ms": c.latency_ms,
            "status_code": c.status_code, "reason": c.reason}

class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine("sqlite:///" + path.as_posix(), connect_args={"timeout": 15})
        @event.listens_for(self.engine, "connect")
        def configure(dbapi, _):
            dbapi.execute("PRAGMA journal_mode=WAL")
            dbapi.execute("PRAGMA busy_timeout=15000")
        Base.metadata.create_all(self.engine)

    def _record(self, s, monitor_id, at, result):
        old = s.scalars(select(Check).where(Check.monitor_id == monitor_id)
                        .order_by(Check.observed_at.desc()).limit(1)).first()
        if old and at <= old.observed_at:
            return False
        s.add(Check(monitor_id=monitor_id, observed_at=at, ok=result.ok, latency_ms=result.latency_ms,
                    status_code=result.status_code, reason=result.reason))
        active = s.scalars(select(Incident).where(Incident.monitor_id == monitor_id,
                            Incident.resolved_at.is_(None))).first()
        if old and not result.ok and not old.ok and active is None:
            s.add(Incident(monitor_id=monitor_id, opened_at=at, reason=result.reason))
        elif old and result.ok and old.ok and active is not None:
            active.resolved_at = at
        return True

    def last_timestamp(self, monitor_id):
        with Session(self.engine) as s:
            return s.scalar(select(func.max(Check.observed_at)).where(Check.monitor_id == monitor_id))

    def record(self, monitor_id, at, result):
        with Session(self.engine) as s, s.begin():
            return self._record(s, monitor_id, at, result)

    def seed_demo(self, targets, now, interval):
        with Session(self.engine) as s, s.begin():
            if s.scalar(select(func.count()).select_from(Check)):
                return
            end = now - now % interval
            # 24 hours of fictional history, never used in live mode.
            for at in range(end - 86400 + interval, end + 1, interval):
                for t in targets:
                    self._record(s, t.id, at, synthetic(t, at // interval))

    def prune(self, now):
        cutoff = now - 30 * 86400
        with Session(self.engine) as s, s.begin():
            s.execute(delete(Check).where(Check.observed_at < cutoff))
            s.execute(delete(Incident).where(Incident.resolved_at < cutoff))

    def snapshot(self, targets, now, hours, interval, mode):
        since = now - hours * 3600
        ids = [t.id for t in targets]
        monitors = []
        with Session(self.engine) as s:
            incidents = s.scalars(select(Incident).where(Incident.monitor_id.in_(ids),
                       (Incident.opened_at >= since) | (Incident.resolved_at.is_(None)) |
                       (Incident.resolved_at >= since)).order_by(Incident.opened_at.desc()).limit(200)).all()
            active_ids = {i.monitor_id for i in incidents if i.resolved_at is None}
            for t in targets:
                rows = list(s.scalars(select(Check).where(Check.monitor_id == t.id,
                              Check.observed_at >= since).order_by(Check.observed_at)).all())
                latest = s.scalars(select(Check).where(Check.monitor_id == t.id)
                                .order_by(Check.observed_at.desc()).limit(1)).first()
                count = len(rows)
                successes = sum(c.ok for c in rows)
                latencies = [c.latency_ms for c in rows if c.ok and c.latency_ms is not None]
                stale = latest is None or now - latest.observed_at > interval * 2 + 20
                status = "unknown" if stale else "down" if t.id in active_ids else "up" if latest.ok else "degraded"
                # At most 56 evenly spaced time buckets; missing buckets are null, never zeros.
                buckets = 48 if hours == 24 else 56
                step = hours * 3600 / buckets
                groups = [[] for _ in range(buckets)]
                for c in rows:
                    i = min(buckets - 1, max(0, int((c.observed_at - since) / step)))
                    groups[i].append(c)
                series = []
                for i, group in enumerate(groups):
                    ls = [c.latency_ms for c in group if c.ok and c.latency_ms is not None]
                    series.append({"at": iso(int(since + i * step)), "count": len(group),
                        "availability": round(100 * sum(c.ok for c in group) / len(group), 2) if group else None,
                        "latency_ms": round(sum(ls) / len(ls)) if ls else None})
                monitors.append({"id":t.id,"name":t.name,"kind":t.kind,"url":t.url,
                    "status":status,"last_check":check_json(latest) if latest else None,
                    "samples":count,"successes":successes,"latency_samples":len(latencies),
                    "latency_total_ms":sum(latencies),"availability":round(successes/count*100,2) if count else None,
                    "latency_ms":round(sum(latencies)/len(latencies)) if latencies else None,
                    "series":series,"recent":[check_json(c) for c in reversed(rows[-15:])]})
            name_by_id = {t.id:t.name for t in targets}
            events = [{"id":i.id,"monitor_id":i.monitor_id,"monitor_name":name_by_id[i.monitor_id],
                       "opened_at":iso(i.opened_at),"resolved_at":iso(i.resolved_at),"reason":i.reason}
                      for i in incidents]
        return {"mode":mode,"as_of":iso(now),"hours":hours,"interval_seconds":interval,
                "monitors":monitors,"incidents":events}
