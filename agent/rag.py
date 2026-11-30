"""Recuperación léxica (BM25) sobre la documentación interna de Aurora Tech."""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from . import config

MAX_CHUNK_CHARS = 900
CHUNK_OVERLAP = 150
BM25_K1 = 1.5
BM25_B = 0.75

_STOPWORDS = {
    "a", "al", "algo", "algunas", "algunos", "ante", "antes", "como", "con",
    "contra", "cual", "cuando", "de", "del", "desde", "donde", "durante",
    "e", "el", "ella", "ellas", "ellos", "en", "entre", "era", "es", "esa",
    "esas", "ese", "eso", "esos", "esta", "estas", "este", "esto", "estos",
    "fue", "ha", "hasta", "hay", "la", "las", "le", "les", "lo", "los",
    "mas", "me", "mi", "mis", "muy", "no", "nos", "o", "otra", "otro",
    "para", "pero", "por", "que", "quien", "se", "sea", "ser", "si", "sin",
    "sobre", "su", "sus", "te", "tiene", "tu", "tus", "un", "una", "uno",
    "unos", "y", "ya", "yo", "es", "son", "the", "of", "to", "and",
}

_TOKEN_RE = re.compile(r"[a-z0-9ñü]+")


@dataclass(frozen=True)
class Chunk:
    doc: str
    seccion: str
    texto: str
    ruta: str


@dataclass(frozen=True)
class SearchHit:
    chunk: Chunk
    score: float


@dataclass
class _Index:
    chunks: list[Chunk]
    tokens: list[list[str]]
    doc_freq: dict[str, int]
    avgdl: float
    mtime: float


_index: _Index | None = None


def _normalize(text: str) -> str:
    """Minúsculas y sin acentos (la ñ se normaliza a n)."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def tokenize(text: str) -> list[str]:
    normalized = _normalize(text)
    return [tok for tok in _TOKEN_RE.findall(normalized) if tok not in _STOPWORDS]


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_CHUNK_CHARS:
        return [text.strip()] if text.strip() else []

    chunks: list[str] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + MAX_CHUNK_CHARS, length)
        if end < length:
            cut = text.rfind("\n\n", start, end)
            if cut < start + 300:
                cut = text.rfind(". ", start, end)
            if cut < start + 300:
                cut = end
            else:
                cut += 1
            piece = text[start:cut].strip()
            if piece:
                chunks.append(piece)
            start = max(cut - CHUNK_OVERLAP, start + 1)
        else:
            piece = text[start:].strip()
            if piece:
                chunks.append(piece)
            break
    return chunks


def _parse_markdown(path: Path) -> list[Chunk]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()

    doc_title = path.stem.replace("-", " ").replace("_", " ").title()
    blocks: list[tuple[str, list[str]]] = []
    current_section = "Introducción"
    current_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("# ") and not stripped.startswith("## "):
            doc_title = stripped[2:].strip()
            continue
        if stripped.startswith("## ") or stripped.startswith("### "):
            if current_lines:
                blocks.append((current_section, current_lines))
            current_section = stripped.lstrip("#").strip()
            current_lines = []
            continue
        if stripped.startswith("> ") and not current_lines:
            # Las notas de cabecera no aportan contenido recuperable.
            continue
        current_lines.append(line)

    if current_lines:
        blocks.append((current_section, current_lines))

    chunks: list[Chunk] = []
    rel = str(path.relative_to(config.BASE_DIR)).replace("\\", "/")
    for section, section_lines in blocks:
        body = "\n".join(section_lines).strip()
        if not body:
            continue
        for piece in _split_long(body):
            chunks.append(Chunk(doc=doc_title, seccion=section, texto=piece, ruta=rel))
    return chunks


def _docs_mtime() -> float:
    latest = 0.0
    if not config.DOCS_DIR.exists():
        return latest
    for path in config.DOCS_DIR.glob("**/*.md"):
        latest = max(latest, path.stat().st_mtime)
    return latest


def _build_index() -> _Index:
    chunks: list[Chunk] = []
    if config.DOCS_DIR.exists():
        for path in sorted(config.DOCS_DIR.glob("**/*.md")):
            chunks.extend(_parse_markdown(path))

    tokens = [tokenize(f"{c.doc} {c.seccion} {c.texto}") for c in chunks]
    doc_freq: dict[str, int] = {}
    for toks in tokens:
        for term in set(toks):
            doc_freq[term] = doc_freq.get(term, 0) + 1

    avgdl = (sum(len(t) for t in tokens) / len(tokens)) if tokens else 0.0
    return _Index(
        chunks=chunks,
        tokens=tokens,
        doc_freq=doc_freq,
        avgdl=avgdl,
        mtime=_docs_mtime(),
    )


def get_index(force: bool = False) -> _Index:
    global _index
    current_mtime = _docs_mtime()
    if force or _index is None or _index.mtime != current_mtime:
        _index = _build_index()
    return _index


def _idf(index: _Index, term: str) -> float:
    n = len(index.chunks)
    df = index.doc_freq.get(term, 0)
    return math.log(1 + (n - df + 0.5) / (df + 0.5))


def search(query: str, k: int = 4) -> list[SearchHit]:
    index = get_index()
    query_tokens = tokenize(query)
    if not query_tokens or not index.chunks:
        return []

    scored: list[SearchHit] = []
    for chunk, toks in zip(index.chunks, index.tokens):
        if not toks:
            continue
        dl = len(toks)
        freq: dict[str, int] = {}
        for tok in toks:
            freq[tok] = freq.get(tok, 0) + 1

        score = 0.0
        for term in set(query_tokens):
            tf = freq.get(term, 0)
            if tf == 0:
                continue
            denom = tf + BM25_K1 * (1 - BM25_B + BM25_B * dl / (index.avgdl or 1.0))
            score += _idf(index, term) * (tf * (BM25_K1 + 1)) / denom

        if score > 0:
            scored.append(SearchHit(chunk=chunk, score=score))

    scored.sort(key=lambda hit: hit.score, reverse=True)
    return scored[: max(1, k)]


def format_hits(hits: list[SearchHit]) -> str:
    if not hits:
        return (
            "No se ha encontrado documentación interna relevante para esa consulta. "
            "Indica al usuario que no hay una política documentada y que contacte con "
            "People Ops o con IT según corresponda."
        )

    parts: list[str] = []
    for i, hit in enumerate(hits, start=1):
        parts.append(
            f"[{i}] {hit.chunk.doc} › {hit.chunk.seccion} "
            f"(puntuación {hit.score:.2f}, fuente: {hit.chunk.ruta})\n"
            f"{hit.chunk.texto}"
        )
    return "\n\n---\n\n".join(parts)


def list_documents() -> dict[str, list[str]]:
    index = get_index()
    result: dict[str, list[str]] = {}
    for chunk in index.chunks:
        sections = result.setdefault(chunk.doc, [])
        if chunk.seccion not in sections:
            sections.append(chunk.seccion)
    return result


def documents_as_markdown() -> str:
    docs = list_documents()
    if not docs:
        return "_No hay documentos cargados._"
    lines: list[str] = []
    for doc, sections in docs.items():
        lines.append(f"### {doc}")
        lines.extend(f"- {section}" for section in sections)
        lines.append("")
    return "\n".join(lines)
