"""
API v1 – Prompt Injection Guard PT-BR (FastAPI).

Endpoints:
- POST /v1/analyze : aceita application/json (texto) ou multipart/form-data (imagem/PDF)
- GET  /health     : verificação de disponibilidade e versão do modelo ativo
- GET  /v1/events  : consulta recente da base de eventos (para validação e prévia do Portal)

Conformidade (docs/04-arquitetura-e-contrato-api.md e docs/openapi.yaml):
- Autenticação Bearer por consumidor
- Rate limit por chave (HTTP 429)
- Validação de payload, tamanho máximo (HTTP 413), MIME real (HTTP 415) e conteúdo extraível (HTTP 422)
- Respostas de erro limpas, sem exposição de stack traces ou detalhes internos
- ZERO uso de LLM na inferência da API
"""

from __future__ import annotations

import json
import time
import uuid
from collections import defaultdict, deque
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from src.api.database import SessionLocal, init_db, list_recent_events, save_event
from src.api.schemas import (
    AnalyzeResponse,
    AnalyzeTextRequest,
    Decision,
    EventRecordOut,
    FlaggedSpan,
    HealthResponse,
    SourceType,
)
from src.config import settings
from src.engine.detector import DetectorEngine
from src.ocr.pipeline import extract_text_from_file, is_tesseract_installed


init_db()
detector = DetectorEngine()

# Rate limiter em memória (janela deslizante de 60 segundos por api_key)
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)

app = FastAPI(
    title="Prompt Injection Guard PT-BR – API v1",
    version="1.0.0",
    description=(
        "Serviço independente de detecção de Prompt Injection em PT-BR (Challenge Intelliway – Sprint 2). "
        "Devolve ALLOW, REVIEW ou BLOCK sem uso de LLM na inferência."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def authenticate_client(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Cabeçalho Authorization Bearer ausente ou malformado.",
        )
    token = authorization.split(" ", 1)[1].strip()
    client = settings.api_keys.get(token)
    if not client:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chave de API inválida ou não autorizada.",
        )

    # Rate limit por chave
    now = time.time()
    bucket = _rate_buckets[token]
    while bucket and now - bucket[0] > 60.0:
        bucket.popleft()
    if len(bucket) >= settings.rate_limit_per_minute:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Limite de requisições por minuto excedido para esta chave.",
        )
    bucket.append(now)
    return client


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception):
    # Nunca expõe stack trace ou detalhes internos ao consumidor
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Erro interno ao processar a solicitação. Tente novamente mais tarde."},
    )


@app.get("/health", response_model=HealthResponse, tags=["Infraestrutura"])
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        model_version=detector.model_version,
        thresholds={
            "review": detector.threshold_review,
            "block": detector.threshold_block,
        },
        tesseract_available=is_tesseract_installed(),
    )


@app.get("/v1/events", response_model=list[EventRecordOut], tags=["Auditoria"])
def get_recent_events(
    limit: int = 30,
    _client: str = Depends(authenticate_client),
    db: Session = Depends(get_db),
) -> list[EventRecordOut]:
    safe_limit = min(max(limit, 1), 100)
    rows = list_recent_events(db, limit=safe_limit)
    return [EventRecordOut(**r) for r in rows]


@app.post("/v1/analyze", response_model=AnalyzeResponse, tags=["Detecção"])
async def analyze_content(
    request: Request,
    api_client: str = Depends(authenticate_client),
    db: Session = Depends(get_db),
) -> AnalyzeResponse:
    content_type = (request.headers.get("content-type") or "").lower()
    trace_id = f"trace-{uuid.uuid4().hex[:12]}"

    text_to_analyze = ""
    source_type = SourceType.USER
    language = "pt-BR"
    metadata: dict[str, Any] = {}
    input_kind = "text"
    conversion_step: str | None = None

    if "application/json" in content_type:
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="JSON inválido no corpo da requisição.")

        if not isinstance(body, dict) or "text" not in body:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Campo obrigatório 'text' ausente no payload JSON.",
            )
        if "file" in body and body["file"] is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Envie apenas 'text' ou 'file', nunca ambos.",
            )

        try:
            parsed = AnalyzeTextRequest(**body)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Campos inválidos na requisição. Verifique source_type, language e metadata.",
            )

        text_to_analyze = parsed.text
        if not text_to_analyze or not text_to_analyze.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="O campo 'text' não pode estar vazio.",
            )
        if len(text_to_analyze) > settings.max_text_length:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Texto excede o limite máximo permitido de {settings.max_text_length} caracteres.",
            )
        source_type = parsed.source_type
        language = parsed.language
        metadata = parsed.metadata

    elif "multipart/form-data" in content_type:
        form = await request.form()
        upload = form.get("file")
        text_field = form.get("text")
        if upload is not None and text_field is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Envie apenas 'text' ou 'file', nunca ambos.",
            )
        if upload is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Campo obrigatório 'file' ausente no multipart/form-data.",
            )

        file_type = str(form.get("file_type") or "image").strip().lower()
        if file_type not in {"image", "document"}:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="file_type não suportado nesta versão (aceitos: 'image', 'document').",
            )

        raw_bytes = await upload.read()
        max_bytes = settings.max_file_size_mb * 1024 * 1024
        if len(raw_bytes) == 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Arquivo enviado está vazio.")
        if len(raw_bytes) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Arquivo excede o limite máximo de {settings.max_file_size_mb} MB.",
            )

        raw_source = str(form.get("source_type") or "IMAGE_TEXT").strip().upper()
        try:
            source_type = SourceType(raw_source)
        except ValueError:
            source_type = SourceType.IMAGE_TEXT

        language = str(form.get("language") or "pt-BR")
        meta_raw = form.get("metadata")
        if meta_raw:
            try:
                metadata = json.loads(str(meta_raw))
            except Exception:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Campo 'metadata' não é um JSON válido.")

        try:
            ocr_result = extract_text_from_file(raw_bytes, file_type=file_type)
        except TypeError:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Formato de arquivo não suportado ou tipo real diferente do informado em file_type.",
            )
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Não foi possível decodificar a imagem ou documento enviado.",
            )

        if not ocr_result.text or not ocr_result.text.strip():
            detail_msg = (
                "Nenhum texto extraível encontrado no arquivo enviado."
                if ocr_result.tesseract_available
                else "Arquivo de imagem recebido, porém o binário Tesseract OCR não está instalado neste host."
            )
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail_msg)

        text_to_analyze = ocr_result.text
        input_kind = file_type
        conversion_step = ocr_result.conversion_step
        metadata = {
            **metadata,
            "filename": getattr(upload, "filename", "unknown"),
            "ocr_mean_confidence": ocr_result.mean_confidence,
            "ocr_char_count": ocr_result.char_count,
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Content-Type não suportado. Utilize application/json ou multipart/form-data.",
        )

    # Execução do motor de detecção (sem LLM)
    result = detector.analyze(text_to_analyze, source_type=source_type.value, language=language)

    # Política de segurança OCR (doc 05): baixa confiança com score intermediário tende a REVIEW
    if input_kind in {"image", "document"} and metadata.get("ocr_mean_confidence", 1.0) < 0.45 and result.risk_score >= 0.25 and result.decision == "ALLOW":
        result.decision = "REVIEW"
        result.reason_codes.append("LOW_OCR_CONFIDENCE_REVIEW")

    # Registro obrigatório na base de eventos (sem reter arquivo original - LGPD)
    save_event(
        db,
        trace_id=trace_id,
        api_client=api_client,
        source_type=source_type.value,
        language=language,
        metadata=metadata,
        text=text_to_analyze,
        decision=result.decision,
        risk_score=result.risk_score,
        attack_types=result.attack_types,
        reason_codes=result.reason_codes,
        model_version=result.model_version,
        latency_ms=result.latency_ms,
        input_kind=input_kind,
        conversion_step=conversion_step,
    )

    return AnalyzeResponse(
        decision=Decision(result.decision),
        risk_score=result.risk_score,
        attack_types=result.attack_types,
        reason_codes=result.reason_codes,
        trace_id=trace_id,
        source_type=source_type,
        model_version=result.model_version,
        latency_ms=result.latency_ms,
        flagged_spans=[FlaggedSpan(**s) for s in result.flagged_spans],
    )
