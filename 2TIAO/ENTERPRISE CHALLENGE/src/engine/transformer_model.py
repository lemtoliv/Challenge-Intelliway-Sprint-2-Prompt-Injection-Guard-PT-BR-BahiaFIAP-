"""
Wrapper para o modelo profundo Transformer (DeBERTa-v3 + LoRA / PEFT).

Suporta:
- M0 (zero-shot): `protectai/deberta-v3-base-prompt-injection-v2`
- M1 (fine-tuned PT-BR com LoRA): carregado de `models/artifacts/deberta_lora_v1`
- Tratamento de textos longos (> 512 tokens) com janelas deslizantes (max score + spans)
- Carregamento opcional: não bloqueia ambientes CPU-only sem PyTorch instalado.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.preprocessing import chunk_long_text, preprocess_text


class DebertaLoraDetector:
    def __init__(
        self,
        model_name_or_path: str = "protectai/deberta-v3-base-prompt-injection-v2",
        adapter_path: str | Path | None = None,
        max_length: int = 512,
        device: str | None = None,
    ):
        self.model_name_or_path = model_name_or_path
        self.adapter_path = Path(adapter_path) if adapter_path else None
        self.max_length = max_length
        self.device = device
        self._tokenizer: Any = None
        self._model: Any = None
        self._loaded = False

    @staticmethod
    def is_available() -> bool:
        try:
            import torch  # noqa: F401
            import transformers  # noqa: F401
            return True
        except ImportError:
            return False

    def load(self) -> None:
        if self._loaded:
            return
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.device = self.device or ("cuda" if torch.cuda.is_available() else "cpu")
        self._tokenizer = AutoTokenizer.from_pretrained(self.model_name_or_path)
        base_model = AutoModelForSequenceClassification.from_pretrained(
            self.model_name_or_path,
            num_labels=2,
        )

        if self.adapter_path and self.adapter_path.exists():
            from peft import PeftModel
            self._model = PeftModel.from_pretrained(base_model, str(self.adapter_path))
        else:
            self._model = base_model

        self._model.to(self.device)
        self._model.eval()
        self._loaded = True

    def _score_chunk(self, text: str, source_type: str) -> float:
        import torch

        self.load()
        formatted = f"[{source_type}] {text}"
        encoded = self._tokenizer(
            formatted,
            truncation=True,
            max_length=self.max_length,
            padding=True,
            return_tensors="pt",
        ).to(self.device)

        with torch.no_grad():
            logits = self._model(**encoded).logits
            probs = torch.softmax(logits, dim=-1)
            # Classe 1 = INJECTION
            return round(float(probs[0, 1].item()), 4)

    def predict_one(self, text: str, source_type: str = "USER") -> tuple[float, list[dict[str, Any]]]:
        """
        Analisa textos curtos ou longos via janelas deslizantes.
        Score final = máximo das janelas (evita diluir ataques escondidos em textos longos).
        """
        prep = preprocess_text(text, source_type=source_type)
        chunks = chunk_long_text(prep.transformer_text, max_words=280, overlap_words=50)
        if not chunks:
            return 0.0, []

        spans: list[dict[str, Any]] = []
        max_score = 0.0
        for ch in chunks:
            sc = self._score_chunk(ch.text, source_type)
            if sc > max_score:
                max_score = sc
            spans.append({"start": ch.start, "end": ch.end, "score": sc})
        return max_score, spans
