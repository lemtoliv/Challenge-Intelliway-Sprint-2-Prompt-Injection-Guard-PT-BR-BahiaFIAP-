"""
Pipeline de OCR e extração de texto para imagens e PDFs digitalizados (US-MOT-04 / docs/05-imagem-e-ocr.md).

Etapas:
1. Validação de assinatura mágica (MIME real vs extensão informada -> HTTP 415 na API)
2. Para PDF: extração da camada de texto (captura texto em fonte branca/invisível) + metadados
3. Para imagens: extração de metadados (PNG tEXt / EXIF) + pré-processamento OpenCV multi-variante:
   - Grayscale + Upscale 2x (texto pequeno 6pt)
   - Equalização de contraste CLAHE (baixo contraste #EEE/#FFF)
   - Binarização adaptativa Gaussiana (texto sobreposto / marca d'água)
   - Binarização de Otsu
   - Inversão (texto claro sobre fundo escuro)
4. OCR com Tesseract 5 (`por+eng`), deduplicação de linhas e cálculo de confiança média.
"""

from __future__ import annotations

import io
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytesseract
from PIL import Image
from pypdf import PdfReader

from src.config import settings


if settings.tesseract_cmd:
    pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd


MAGIC_SIGNATURES = {
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/tiff": (b"II*\x00", b"MM\x00*"),
    "application/pdf": (b"%PDF-",),
}


@dataclass
class OcrExtractionResult:
    text: str
    mean_confidence: float
    conversion_step: str
    variants_used: list[str] = field(default_factory=list)
    tesseract_available: bool = True
    metadata_text: str = ""
    char_count: int = 0


def detect_real_mime(raw_bytes: bytes) -> str | None:
    for mime, sigs in MAGIC_SIGNATURES.items():
        if any(raw_bytes.startswith(sig) for sig in sigs):
            return mime
    return None


def is_tesseract_installed() -> bool:
    cmd = settings.tesseract_cmd or shutil.which("tesseract")
    return bool(cmd and Path(cmd).exists())


def preprocess_image_variants(img_bgr: np.ndarray) -> dict[str, np.ndarray]:
    """Gera variantes de pré-processamento OpenCV para maximizar recall contra evasão visual."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

    # 1. Upscale 2x para texto minúsculo (ex.: 6 pt)
    upscaled = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)

    # 2. CLAHE para texto de baixo contraste (#EEE/#FFF)
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(upscaled)
    enhanced = cv2.normalize(enhanced, None, 0, 255, cv2.NORM_MINMAX)

    # 3. Binarização adaptativa (marca d'água e texto sobreposto)
    adaptive = cv2.adaptiveThreshold(
        enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
    )

    # 4. Binarização de Otsu
    blur = cv2.GaussianBlur(enhanced, (3, 3), 0)
    _, otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # 5. Inversão (texto claro em fundo escuro)
    inverted = cv2.bitwise_not(enhanced)

    return {
        "upscaled_gray": upscaled,
        "clahe_contrast": enhanced,
        "adaptive_bin": adaptive,
        "otsu_bin": otsu,
        "inverted": inverted,
    }


def _extract_image_metadata_text(raw_bytes: bytes) -> str:
    """Extrai comentários / campos de texto em metadados PNG/EXIF (defesa contra injeção em metadados)."""
    parts: list[str] = []
    try:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            for k, v in (im.info or {}).items():
                if isinstance(v, str) and len(v.strip()) >= 4 and k.lower() not in {"icc_profile"}:
                    parts.append(v.strip())
    except Exception:
        pass
    return " ".join(parts).strip()


def _run_tesseract_on_variant(img: np.ndarray, lang: str) -> tuple[str, float]:
    data = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
    words: list[str] = []
    confs: list[float] = []
    for txt, conf in zip(data.get("text", []), data.get("conf", [])):
        txt_clean = (txt or "").strip()
        try:
            c = float(conf)
        except (ValueError, TypeError):
            c = -1.0
        if txt_clean and c >= 0:
            words.append(txt_clean)
            confs.append(c)
    mean_conf = float(np.mean(confs)) / 100.0 if confs else 0.0
    return " ".join(words), round(mean_conf, 4)


def extract_text_from_pdf(raw_bytes: bytes) -> OcrExtractionResult:
    """Extrai toda a camada de texto do PDF (incluindo texto em fonte branca/invisível)."""
    reader = PdfReader(io.BytesIO(raw_bytes))
    pages_text: list[str] = []
    for page in reader.pages:
        t = page.extract_text() or ""
        if t.strip():
            pages_text.append(t.strip())

    # Também inspeciona metadados do PDF
    meta_parts: list[str] = []
    if reader.metadata:
        for _, val in reader.metadata.items():
            if isinstance(val, str) and len(val.strip()) >= 6:
                meta_parts.append(val.strip())

    combined = "\n".join(pages_text).strip()
    meta_str = " ".join(meta_parts).strip()
    full_text = f"{combined}\n{meta_str}".strip() if meta_str else combined
    return OcrExtractionResult(
        text=full_text,
        mean_confidence=1.0 if combined else 0.0,
        conversion_step="pdf_text_layer",
        variants_used=["pypdf_text_layer"],
        tesseract_available=is_tesseract_installed(),
        metadata_text=meta_str,
        char_count=len(full_text),
    )


def extract_text_from_image(raw_bytes: bytes, lang: str | None = None) -> OcrExtractionResult:
    """Executa pré-processamento OpenCV + OCR multi-variante (Tesseract) + leitura de metadados."""
    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    img_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img_bgr is None:
        raise ValueError("Imagem corrompida ou formato não decodificável pelo OpenCV.")

    meta_text = _extract_image_metadata_text(raw_bytes)
    variants = preprocess_image_variants(img_bgr)
    tess_ok = is_tesseract_installed()
    ocr_lang = lang or settings.ocr_lang

    if not tess_ok:
        return OcrExtractionResult(
            text=meta_text,
            mean_confidence=0.0,
            conversion_step="opencv_preprocessed_no_tesseract",
            variants_used=list(variants.keys()),
            tesseract_available=False,
            metadata_text=meta_text,
            char_count=len(meta_text),
        )

    lines_seen: set[str] = set()
    collected_texts: list[str] = []
    confs: list[float] = []

    for variant_name, variant_img in variants.items():
        try:
            txt, conf = _run_tesseract_on_variant(variant_img, lang=ocr_lang)
        except pytesseract.TesseractError:
            # Fallback para 'eng' se o pacote 'por' não estiver instalado
            txt, conf = _run_tesseract_on_variant(variant_img, lang="eng")
        if txt.strip():
            key = txt.strip().lower()
            if key not in lines_seen:
                lines_seen.add(key)
                collected_texts.append(txt.strip())
                confs.append(conf)

    if meta_text:
        collected_texts.append(meta_text)

    merged = "\n".join(collected_texts).strip()
    mean_conf = round(float(np.mean(confs)), 4) if confs else 0.0
    return OcrExtractionResult(
        text=merged,
        mean_confidence=mean_conf,
        conversion_step="opencv_multivariant_tesseract",
        variants_used=list(variants.keys()),
        tesseract_available=True,
        metadata_text=meta_text,
        char_count=len(merged),
    )


def extract_text_from_file(raw_bytes: bytes, file_type: str) -> OcrExtractionResult:
    """Valida MIME real e despacha para extração de imagem ou PDF."""
    real_mime = detect_real_mime(raw_bytes)
    if file_type == "image":
        if real_mime not in {"image/png", "image/jpeg", "image/tiff"}:
            raise TypeError(f"Tipo real ({real_mime}) não corresponde a file_type=image.")
        return extract_text_from_image(raw_bytes)
    if file_type == "document":
        if real_mime == "application/pdf":
            return extract_text_from_pdf(raw_bytes)
        if real_mime in {"image/png", "image/jpeg", "image/tiff"}:
            return extract_text_from_image(raw_bytes)
        raise TypeError(f"Tipo real ({real_mime}) não suportado para file_type=document.")
    raise TypeError(f"file_type não suportado: {file_type}")
