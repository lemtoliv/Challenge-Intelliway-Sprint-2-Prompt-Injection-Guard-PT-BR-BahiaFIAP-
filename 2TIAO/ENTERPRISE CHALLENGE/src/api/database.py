"""
Camada de persistência da base de eventos (SQLAlchemy).

Compatível com:
- SQLite por padrão local (`sqlite:///./data/events.db`) - zero-setup
- PostgreSQL via `DATABASE_URL` no Docker Compose (alinhado a docs/04-arquitetura-e-contrato-api.md)
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Column, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from src.config import DATA_DIR, settings


DATA_DIR.mkdir(parents=True, exist_ok=True)
Base = declarative_base()


class AnalysisEvent(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    trace_id = Column(String(64), unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    api_client = Column(String(128), nullable=False)
    source_type = Column(String(32), nullable=False, default="USER")
    language = Column(String(16), nullable=False, default="pt-BR")
    metadata_json = Column(Text, nullable=False, default="{}")
    text = Column(Text, nullable=False)
    decision = Column(String(16), nullable=False)
    risk_score = Column(Float, nullable=False)
    attack_types_json = Column(Text, nullable=False, default="[]")
    reason_codes_json = Column(Text, nullable=False, default="[]")
    model_version = Column(String(64), nullable=False)
    latency_ms = Column(Float, nullable=False)
    input_kind = Column(String(24), nullable=False, default="text")
    conversion_step = Column(String(64), nullable=True)


def _create_db_engine(database_url: str | None = None):
    url = database_url or settings.database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)


engine = _create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def save_event(
    db: Session,
    *,
    trace_id: str,
    api_client: str,
    source_type: str,
    language: str,
    metadata: dict[str, Any],
    text: str,
    decision: str,
    risk_score: float,
    attack_types: list[str],
    reason_codes: list[str],
    model_version: str,
    latency_ms: float,
    input_kind: str = "text",
    conversion_step: str | None = None,
) -> AnalysisEvent:
    record = AnalysisEvent(
        trace_id=trace_id,
        api_client=api_client,
        source_type=source_type,
        language=language,
        metadata_json=json.dumps(metadata or {}, ensure_ascii=False),
        text=text,
        decision=decision,
        risk_score=risk_score,
        attack_types_json=json.dumps(attack_types or [], ensure_ascii=False),
        reason_codes_json=json.dumps(reason_codes or [], ensure_ascii=False),
        model_version=model_version,
        latency_ms=latency_ms,
        input_kind=input_kind,
        conversion_step=conversion_step,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_recent_events(db: Session, limit: int = 30) -> list[dict[str, Any]]:
    rows = db.query(AnalysisEvent).order_by(AnalysisEvent.id.desc()).limit(limit).all()
    items: list[dict[str, Any]] = []
    for r in rows:
        preview = r.text[:140] + ("..." if len(r.text) > 140 else "")
        items.append(
            {
                "trace_id": r.trace_id,
                "created_at": r.created_at.isoformat() if r.created_at else "",
                "api_client": r.api_client,
                "source_type": r.source_type,
                "language": r.language,
                "text_preview": preview,
                "decision": r.decision,
                "risk_score": r.risk_score,
                "attack_types": json.loads(r.attack_types_json or "[]"),
                "reason_codes": json.loads(r.reason_codes_json or "[]"),
                "model_version": r.model_version,
                "latency_ms": r.latency_ms,
                "input_kind": r.input_kind,
                "conversion_step": r.conversion_step,
            }
        )
    return items
