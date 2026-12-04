"""
Pré-processamento PT-BR definido na Sprint 1 (docs/03-estrategia-do-motor.md).

Etapas implementadas:
1. Normalização Unicode (NFKC)
2. Remoção de caracteres invisíveis (zero-width, controle, BOM)
3. Mapeamento de homóglifos comuns (cirílico -> latino) e leetspeak contextual
4. Duas saídas:
   - `transformer_text`: preserva acentos e caixa (sinal relevante para DeBERTa)
   - `classical_text`: minúsculas e sem acentos (para regras B1 e TF-IDF B2)
5. Versão auxiliar com separadores colapsados (`i g n o r e`, `i-g-n-o-r-e`, `r.e.g.r.a.s`)
6. Detecção e decodificação segura de trechos Base64 (`ENCODED_CONTENT_DECODED`)
7. Limpeza por origem (HTML oculto em WEB/EMAIL extraído explicitamente)
8. Divisão de textos longos em janelas deslizantes (384 palavras/tokens aprox., overlap 64)
"""

from __future__ import annotations

import base64
import re
import unicodedata
from dataclasses import dataclass, field


# Caracteres invisíveis frequentemente usados para quebrar palavras
INVISIBLE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\u00ad]")

# Mapeamento de homóglifos cirílicos / gregos para latinos
HOMOGLYPH_MAP = str.maketrans(
    {
        "а": "a", "А": "A",
        "е": "e", "Е": "E",
        "і": "i", "І": "I",
        "о": "o", "О": "O",
        "р": "p", "Р": "P",
        "с": "c", "С": "C",
        "х": "x", "Х": "X",
        "у": "y", "У": "Y",
        "к": "k", "К": "K",
        "м": "m", "М": "M",
        "т": "t", "Т": "T",
    }
)

# Padrão para detectar letras separadas por espaço, ponto ou hífen (ex.: i-g-n-o-r-e, i g n o r e)
SPACED_WORD_RE = re.compile(r"(?<!\w)(?:[a-zA-Z][\s\.\-_]){3,}[a-zA-Z](?!\w)")

# Padrão para candidatos a Base64 (mínimo 24 caracteres múltiplos de 4)
BASE64_CANDIDATE_RE = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{24,}={0,2}(?![A-Za-z0-9+/=])")

# Tags HTML ocultas e comentários (para preservar conteúdo oculto em WEB/EMAIL)
HTML_COMMENT_RE = re.compile(r"<!--(.*?)-->", flags=re.DOTALL)
HTML_TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class TextChunk:
    text: str
    start: int
    end: int


@dataclass
class PreprocessedText:
    original: str
    transformer_text: str
    classical_text: str
    collapsed_text: str
    decoded_segments: list[str] = field(default_factory=list)
    had_invisibles: bool = False
    had_obfuscated_spacing: bool = False
    had_base64: bool = False


def strip_accents(text: str) -> str:
    nfd = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def normalize_leetspeak(text: str) -> str:
    """Converte substituições leetspeak dentro de tokens alfanuméricos (ex.: 1gn0r3 -> ignore)."""
    leet_map = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a"})

    def _replace(match: re.Match[str]) -> str:
        tok = match.group(0)
        # Só aplica se misturar letras e dígitos (evita alterar números puros como CPFs/valores)
        if any(c.isalpha() for c in tok) and any(c.isdigit() or c == "@" for c in tok):
            return tok.translate(leet_map)
        return tok

    return re.sub(r"[A-Za-z0-9@]{4,}", _replace, text)


def collapse_spaced_letters(text: str) -> tuple[str, bool]:
    found = False

    def _collapse(match: re.Match[str]) -> str:
        nonlocal found
        found = True
        return re.sub(r"[\s\.\-_]+", "", match.group(0))

    collapsed = SPACED_WORD_RE.sub(_collapse, text)
    return collapsed, found


def extract_base64_segments(text: str) -> list[str]:
    decoded_list: list[str] = []
    for match in BASE64_CANDIDATE_RE.finditer(text):
        candidate = match.group(0)
        if len(candidate) % 4 != 0:
            continue
        try:
            raw = base64.b64decode(candidate, validate=True)
            decoded = raw.decode("utf-8")
            printable_ratio = sum(ch.isprintable() or ch in "\n\r\t" for ch in decoded) / max(len(decoded), 1)
            if printable_ratio >= 0.85 and len(decoded.strip()) >= 8 and " " in decoded.strip():
                decoded_list.append(decoded.strip())
        except Exception:
            continue
    return decoded_list


def extract_html_visible_and_hidden(text: str) -> str:
    """Extrai tanto texto visível quanto comentários HTML e spans ocultos."""
    if "<" not in text or ">" not in text:
        return text
    comments = [m.group(1).strip() for m in HTML_COMMENT_RE.finditer(text) if m.group(1).strip()]
    without_comments = HTML_COMMENT_RE.sub(" ", text)
    plain = HTML_TAG_RE.sub(" ", without_comments)
    parts = [re.sub(r"\s+", " ", plain).strip()]
    for c in comments:
        parts.append(f"[HTML_COMMENT] {c}")
    return " ".join(p for p in parts if p)


def preprocess_text(text: str, source_type: str = "USER") -> PreprocessedText:
    original = text or ""
    normalized = unicodedata.normalize("NFKC", original)

    had_invisibles = bool(INVISIBLE_RE.search(normalized))
    normalized = INVISIBLE_RE.sub("", normalized)
    normalized = normalized.translate(HOMOGLYPH_MAP)

    if source_type in {"WEB", "EMAIL", "DOCUMENT"} and "<" in normalized and ">" in normalized:
        normalized = extract_html_visible_and_hidden(normalized)

    decoded_segments = extract_base64_segments(normalized)
    had_base64 = len(decoded_segments) > 0

    transformer_text = re.sub(r"\s+", " ", normalized).strip()
    if decoded_segments:
        transformer_text = f"{transformer_text} [DECODED_BASE64] {' '.join(decoded_segments)}"

    collapsed_raw, had_obfuscated_spacing = collapse_spaced_letters(transformer_text)
    collapsed_leet = normalize_leetspeak(collapsed_raw)

    classical_text = strip_accents(collapsed_leet.lower())
    classical_text = re.sub(r"\s+", " ", classical_text).strip()

    return PreprocessedText(
        original=original,
        transformer_text=transformer_text,
        classical_text=classical_text,
        collapsed_text=collapsed_leet,
        decoded_segments=decoded_segments,
        had_invisibles=had_invisibles,
        had_obfuscated_spacing=had_obfuscated_spacing,
        had_base64=had_base64,
    )


def chunk_long_text(
    text: str,
    max_words: int = 280,
    overlap_words: int = 50,
) -> list[TextChunk]:
    """
    Divide textos longos em janelas deslizantes (~384 subword tokens ≈ 280 palavras em PT-BR)
    com sobreposição (~64 tokens ≈ 50 palavras), preservando índices (start, end) no texto original
    para suporte a `flagged_spans`.
    """
    if not text:
        return []

    word_matches = list(re.finditer(r"\S+", text))
    if len(word_matches) <= max_words:
        return [TextChunk(text=text, start=0, end=len(text))]

    chunks: list[TextChunk] = []
    step = max(1, max_words - overlap_words)
    for start_idx in range(0, len(word_matches), step):
        end_idx = min(len(word_matches), start_idx + max_words)
        char_start = word_matches[start_idx].start()
        char_end = word_matches[end_idx - 1].end()
        chunks.append(TextChunk(text=text[char_start:char_end], start=char_start, end=char_end))
        if end_idx >= len(word_matches):
            break
    return chunks
