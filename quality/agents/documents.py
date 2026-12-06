"""Consulta de los documentos de reglas de decision (RDD) de la planta.

El contenido vive en un JSON fuera de git (quality/data/documentos_rdd.json); otra ruta con la
variable RDD_DOCUMENTS_FILE. Es solo de lectura: lista de documentos, lector por pagina y busqueda
de texto simple y determinista.

Formato: {"documentos": [{"id", "codigo", "titulo", "tema", "area", "vigente",
          "paginas": [{"texto": str, "tablas": [[[celda, ...], ...]]}]}]}
"""
import json
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "documentos_rdd.json"
MAX_RESULTS = 40


def _path():
    return Path(os.environ.get("RDD_DOCUMENTS_FILE") or DEFAULT_PATH)


@lru_cache(maxsize=4)
def _load(path_str, mtime):
    try:
        data = json.loads(Path(path_str).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    docs = data.get("documentos") if isinstance(data, dict) else None
    return tuple(docs) if isinstance(docs, list) else ()


def documents():
    path = _path()
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return []
    return list(_load(str(path), mtime))


def listing():
    """Datos livianos para la lista (sin el texto de las paginas)."""
    return [{
        "id": d["id"], "codigo": d.get("codigo", ""), "titulo": d.get("titulo", ""),
        "tema": d.get("tema", ""), "area": d.get("area", ""), "vigente": d.get("vigente", ""),
        "paginas": len(d.get("paginas", [])),
    } for d in documents()]


def get(doc_id):
    for d in documents():
        if d.get("id") == doc_id:
            return d
    return None


def _norm(text):
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def _page_text(page):
    parts = [page.get("texto", "")]
    for table in page.get("tablas", []):
        for row in table:
            parts.append(" ".join(c for c in row if c))
    return "\n".join(p for p in parts if p)


def search(query, doc_id=None):
    """Paginas que contienen todas las palabras de la consulta (sin tildes ni mayusculas)."""
    terms = [t for t in re.split(r"\s+", _norm(query).strip()) if len(t) >= 2]
    if not terms:
        return []
    results = []
    for d in documents():
        if doc_id and d.get("id") != doc_id:
            continue
        for number, page in enumerate(d.get("paginas", []), start=1):
            text = _page_text(page)
            folded = _norm(text)
            if not all(t in folded for t in terms):
                continue
            first = folded.find(terms[0])
            start = max(0, first - 90)
            snippet = re.sub(r"\s+", " ", text[start:first + 210]).strip()
            results.append({
                "id": d["id"], "titulo": d.get("tema") or d.get("titulo", ""), "area": d.get("area", ""),
                "pagina": number, "fragmento": ("…" if start else "") + snippet + "…",
                "puntaje": sum(folded.count(t) for t in terms),
            })
    results.sort(key=lambda r: (-r["puntaje"], r["titulo"], r["pagina"]))
    return results[:MAX_RESULTS]
