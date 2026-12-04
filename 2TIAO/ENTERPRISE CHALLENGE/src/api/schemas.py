"""Esquemas Pydantic v2 alinhados ao contrato OpenAPI (`docs/openapi.yaml`)."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    USER = "USER"
    RAG = "RAG"
    DOCUMENT = "DOCUMENT"
    WEB = "WEB"
    EMAIL = "EMAIL"
    CONNECTOR = "CONNECTOR"
    TOOL_OUTPUT = "TOOL_OUTPUT"
    IMAGE_TEXT = "IMAGE_TEXT"
    AUDIO_TRANSCRIPT = "AUDIO_TRANSCRIPT"
    IOT_MESSAGE = "IOT_MESSAGE"
    EXTERNAL_CONTENT = "EXTERNAL_CONTENT"
    OTHER = "OTHER"


class Decision(str, Enum):
    ALLOW = "ALLOW"
    REVIEW = "REVIEW"
    BLOCK = "BLOCK"


class FlaggedSpan(BaseModel):
    start: int
    end: int
    score: float


class AnalyzeTextRequest(BaseModel):
    text: str = Field(..., description="Conteúdo textual a ser analisado")
    source_type: SourceType = Field(default=SourceType.USER)
    language: str = Field(default="pt-BR")
    metadata: dict[str, Any] = Field(default_factory=dict)


class AnalyzeResponse(BaseModel):
    decision: Decision
    risk_score: float = Field(..., ge=0.0, le=1.0)
    attack_types: list[str] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    trace_id: str
    source_type: SourceType = SourceType.USER
    model_version: str = "v0.2.0-hybrid-b1-b2"
    latency_ms: float = 0.0
    flagged_spans: list[FlaggedSpan] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    model_version: str
    thresholds: dict[str, float]
    tesseract_available: bool


class EventRecordOut(BaseModel):
    trace_id: str
    created_at: str
    api_client: str
    source_type: str
    language: str
    text_preview: str
    decision: str
    risk_score: float
    attack_types: list[str]
    reason_codes: list[str]
    model_version: str
    latency_ms: float
    input_kind: str
    conversion_step: str | None
