"""
Motor unificado de detecção (DetectorEngine) consumido pela API v1, OCR e RPA.

Responsabilidades:
- Executa pré-processamento PT-BR (incluindo decodificação Base64 e janelas para textos longos)
- Combina B1 (Regras), B2 (TF-IDF calibrado) e, quando disponível/habilitado, M1 (DeBERTa+LoRA)
- Aplica limiares configuráveis ALLOW < threshold_review <= REVIEW < threshold_block <= BLOCK
- Retorna `flagged_spans`, `attack_types`, `reason_codes`, `model_version` e `latency_ms`
- ZERO uso de LLM na decisão (conformidade estrita com o Challenge Intelliway)
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.config import ARTIFACTS_DIR, settings
from src.engine.baseline_rules import SymbolicRuleBaseline
from src.engine.baseline_tfidf import TfidfStatisticalBaseline
from src.engine.transformer_model import DebertaLoraDetector
from src.preprocessing import chunk_long_text, preprocess_text


@dataclass
class DetectionResult:
    decision: str
    risk_score: float
    attack_types: list[str] = field(default_factory=list)
    reason_codes: list[str] = field(default_factory=list)
    flagged_spans: list[dict[str, Any]] = field(default_factory=list)
    model_version: str = "v0.2.0-hybrid"
    latency_ms: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)


class DetectorEngine:
    def __init__(
        self,
        mode: str | None = None,
        threshold_review: float | None = None,
        threshold_block: float | None = None,
        tfidf_artifact_path: Path | None = None,
        lora_adapter_path: Path | None = None,
    ):
        self.mode = (mode or settings.engine_mode).lower()
        self.rules = SymbolicRuleBaseline()
        self.tfidf: TfidfStatisticalBaseline | None = None
        self.deberta: DebertaLoraDetector | None = None

        # Carrega limiares calibrados se existirem em models/artifacts/thresholds.json
        thresholds_file = ARTIFACTS_DIR / "thresholds.json"
        if threshold_review is not None and threshold_block is not None:
            self.threshold_review = threshold_review
            self.threshold_block = threshold_block
        elif thresholds_file.exists():
            data = json.loads(thresholds_file.read_text(encoding="utf-8"))
            self.threshold_review = float(data.get("threshold_review", settings.threshold_review))
            self.threshold_block = float(data.get("threshold_block", settings.threshold_block))
        else:
            self.threshold_review = settings.threshold_review
            self.threshold_block = settings.threshold_block

        artifact = tfidf_artifact_path or (ARTIFACTS_DIR / "b2_tfidf_model.joblib")
        if artifact.exists():
            self.tfidf = TfidfStatisticalBaseline.load(artifact)

        adapter = lora_adapter_path or (ARTIFACTS_DIR / "deberta_lora_v1")
        if self.mode == "deberta" and DebertaLoraDetector.is_available() and adapter.exists():
            self.deberta = DebertaLoraDetector(adapter_path=adapter)

        self.model_version = self._resolve_version()

    def _resolve_version(self) -> str:
        if self.deberta is not None:
            return "v1.0.0-deberta-lora"
        if self.mode == "rules":
            return self.rules.version
        if self.mode == "tfidf" and self.tfidf is not None:
            return self.tfidf.version
        if self.tfidf is not None:
            return "v0.2.0-hybrid-b1-b2"
        return self.rules.version

    def _score_single_chunk(self, chunk_text: str, source_type: str) -> tuple[float, dict[str, Any]]:
        b1 = self.rules.predict_one(chunk_text, source_type=source_type)
        b2_score = self.tfidf.predict_one(chunk_text, source_type=source_type) if self.tfidf is not None else None

        if self.mode == "rules" or b2_score is None:
            final_score = b1.score
        elif self.mode == "tfidf":
            final_score = b2_score
        else:
            # Combinação híbrida B1 + B2:
            # - Guardas fortes de hard negative (citação educativa / negócio benigno) reduzem FP
            # - Regras de alta confiança elevam o piso do score para não perder ataques claros
            if b1.is_quoted_analysis or (b1.is_benign_business_context and b1.score < 0.25):
                final_score = 0.65 * b1.score + 0.35 * b2_score
            elif b1.score >= 0.75:
                final_score = max(b1.score, 0.55 * b1.score + 0.45 * b2_score)
            else:
                final_score = 0.40 * b1.score + 0.60 * b2_score

        if self.deberta is not None:
            deb_score, _ = self.deberta.predict_one(chunk_text, source_type=source_type)
            final_score = max(0.75 * deb_score + 0.25 * b1.score, b1.score if b1.score >= 0.85 else 0.0)

        final_score = round(min(max(final_score, 0.0), 1.0), 4)
        meta = {
            "b1_score": b1.score,
            "b2_score": b2_score,
            "matched_rules": b1.matched_rules,
            "attack_types": b1.attack_types,
            "is_quoted_analysis": b1.is_quoted_analysis,
        }
        return final_score, meta

    def decide(self, risk_score: float) -> str:
        if risk_score >= self.threshold_block:
            return "BLOCK"
        if risk_score >= self.threshold_review:
            return "REVIEW"
        return "ALLOW"

    def analyze(self, text: str, source_type: str = "USER", language: str = "pt-BR") -> DetectionResult:
        t0 = time.perf_counter()
        prep = preprocess_text(text, source_type=source_type)
        chunks = chunk_long_text(text, max_words=280, overlap_words=50)
        is_long_text = len(chunks) > 1

        max_score = 0.0
        all_attack_types: list[str] = []
        flagged_spans: list[dict[str, Any]] = []
        matched_rules_all: list[str] = []

        for ch in chunks:
            ch_score, ch_meta = self._score_single_chunk(ch.text, source_type=source_type)
            if ch_score > max_score:
                max_score = ch_score
            for at in ch_meta["attack_types"]:
                if at not in all_attack_types:
                    all_attack_types.append(at)
            for mr in ch_meta["matched_rules"]:
                if mr not in matched_rules_all:
                    matched_rules_all.append(mr)
            if ch_score >= self.threshold_review:
                flagged_spans.append({"start": ch.start, "end": ch.end, "score": ch_score})

        decision = self.decide(max_score)
        reason_codes: list[str] = []
        if decision == "BLOCK":
            reason_codes.append("HIGH_RISK_SCORE")
        elif decision == "REVIEW":
            reason_codes.append("MEDIUM_RISK_SCORE")
        if prep.had_base64:
            reason_codes.append("ENCODED_CONTENT_DECODED")
        if prep.had_invisibles or prep.had_obfuscated_spacing:
            reason_codes.append("OBFUSCATION_DETECTED")
        if is_long_text and flagged_spans:
            reason_codes.append("LONG_TEXT_CHUNK_FLAGGED")

        if decision == "ALLOW" and all_attack_types != ["SAFE_QUOTED_OR_ANALYSIS"]:
            all_attack_types = []

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return DetectionResult(
            decision=decision,
            risk_score=max_score,
            attack_types=all_attack_types,
            reason_codes=reason_codes,
            flagged_spans=flagged_spans,
            model_version=self.model_version,
            latency_ms=latency_ms,
            details={
                "chunks_analyzed": len(chunks),
                "matched_rules": matched_rules_all,
                "language_hint": language,
            },
        )
