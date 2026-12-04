"""
Baseline B2 – Abordagem estatística: TF-IDF (word 1-2 + char_wb 3-5) + classificador clássico.

Características (docs/03-estrategia-do-motor.md):
- Usa prefixo `[SOURCE_TYPE]` no texto para capturar o contexto de origem
- Combina n-gramas de palavras (1-2) e caracteres (3-5) para robustez contra erros de OCR e ruído
- Compara Regressão Logística e SVM Linear calibrado na validação e persiste o melhor artefato
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from src.preprocessing import preprocess_text


def format_for_tfidf(text: str, source_type: str = "USER") -> str:
    prep = preprocess_text(text, source_type=source_type)
    return f"[{source_type.lower()}] {prep.classical_text}"


def _build_vectorizer() -> FeatureUnion:
    return FeatureUnion(
        [
            (
                "word_tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    min_df=1,
                    max_features=12000,
                    sublinear_tf=True,
                ),
            ),
            (
                "char_tfidf",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=2,
                    max_features=20000,
                    sublinear_tf=True,
                ),
            ),
        ]
    )


class TfidfStatisticalBaseline:
    """Baseline B2: TF-IDF híbrido palavra+caractere com classificador linear calibrado."""

    version = "v0.2.0-b2-tfidf"

    def __init__(self, pipeline: Pipeline | None = None, classifier_name: str = "logistic_regression"):
        self.pipeline = pipeline
        self.classifier_name = classifier_name

    def fit(
        self,
        train_texts: list[str],
        train_labels: list[int],
        train_sources: list[str],
        val_texts: list[str] | None = None,
        val_labels: list[int] | None = None,
        val_sources: list[str] | None = None,
    ) -> dict[str, Any]:
        x_train = [format_for_tfidf(t, s) for t, s in zip(train_texts, train_sources)]
        y_train = np.asarray(train_labels, dtype=int)

        candidates: dict[str, Pipeline] = {
            "logistic_regression": Pipeline(
                [
                    ("features", _build_vectorizer()),
                    (
                        "clf",
                        LogisticRegression(
                            C=3.0,
                            max_iter=1000,
                            class_weight="balanced",
                            random_state=42,
                        ),
                    ),
                ]
            ),
            "calibrated_linear_svc": Pipeline(
                [
                    ("features", _build_vectorizer()),
                    (
                        "clf",
                        CalibratedClassifierCV(
                            LinearSVC(C=1.0, class_weight="balanced", random_state=42),
                            cv=3,
                            method="sigmoid",
                        ),
                    ),
                ]
            ),
        }

        comparison: dict[str, float] = {}
        best_name = "logistic_regression"
        best_auc = -1.0

        x_val = (
            [format_for_tfidf(t, s) for t, s in zip(val_texts, val_sources or ["USER"] * len(val_texts))]
            if val_texts is not None
            else None
        )

        for name, pipe in candidates.items():
            pipe.fit(x_train, y_train)
            if x_val is not None and val_labels is not None:
                probs = pipe.predict_proba(x_val)[:, 1]
                auc = float(roc_auc_score(val_labels, probs))
                comparison[name] = round(auc, 4)
                if auc > best_auc:
                    best_auc = auc
                    best_name = name

        self.pipeline = candidates[best_name]
        self.classifier_name = best_name
        return {
            "selected_classifier": best_name,
            "val_auc_comparison": comparison,
        }

    def predict_proba(self, texts: list[str], source_types: list[str] | None = None) -> list[float]:
        if self.pipeline is None:
            raise RuntimeError("Modelo B2 (TF-IDF) não treinado ou não carregado.")
        sources = source_types or ["USER"] * len(texts)
        x = [format_for_tfidf(t, s) for t, s in zip(texts, sources)]
        probs = self.pipeline.predict_proba(x)[:, 1]
        return [round(float(p), 4) for p in probs]

    def predict_one(self, text: str, source_type: str = "USER") -> float:
        return self.predict_proba([text], [source_type])[0]

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "version": self.version,
                "classifier_name": self.classifier_name,
                "pipeline": self.pipeline,
            },
            path,
        )

    @classmethod
    def load(cls, path: Path) -> "TfidfStatisticalBaseline":
        payload = joblib.load(path)
        model = cls(pipeline=payload["pipeline"], classifier_name=payload.get("classifier_name", "logistic_regression"))
        model.version = payload.get("version", cls.version)
        return model
