"""Registro de consultas a la guia de reglas y exportacion a CSV para analisis estadistico."""
import csv
import json
import logging
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone

logger = logging.getLogger(__name__)
QUERIES_FILE = "consultas_guia.jsonl"


def _queries_path():
    return Path(settings.ANALYSIS_LOG_DIR) / QUERIES_FILE


def log_guide_query(user, query, area, results):
    """Agrega una linea JSON por consulta. Nunca lanza excepciones."""
    try:
        top = results[0] if results else {}
        entry = {
            "fecha": timezone.now().isoformat(), "usuario": getattr(user, "username", ""),
            "consulta": query, "area": area or "", "n_resultados": len(results),
            "regla_principal": top.get("id", ""), "encontro_regla": bool(results),
        }
        path = _queries_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        logger.warning("No se pudo registrar la consulta a la guia", exc_info=True)


def _safe(value):
    """Evita que Excel interprete texto escrito por usuarios como una formula."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _response(filename):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")  # para que Excel lea bien los acentos
    return response


def analyses_csv(queryset):
    rows = list(queryset)
    keys = []
    for r in rows:
        for stage, params in (r.measurements or {}).items():
            for key in params:
                col = f"{stage}.{key}"
                if col not in keys:
                    keys.append(col)
    response = _response("analisis_lotes.csv")
    writer = csv.writer(response)
    writer.writerow(["id", "fecha", "usuario", "lote", "marca", "formato", "decision_sistema",
                     "decision_especialista", "comentario_especialista", *keys])
    for r in rows:
        m = r.measurements or {}
        writer.writerow([
            r.id, timezone.localtime(r.created_at).isoformat(timespec="seconds"),
            _safe(getattr(r.user, "username", "")), _safe(r.lot_code), _safe(r.brand),
            _safe(r.package_format), r.decision, r.final_decision, _safe(r.final_comment),
            *[m.get(c.split(".", 1)[0], {}).get(c.split(".", 1)[1], "") for c in keys],
        ])
    return response


def queries_csv():
    response = _response("consultas_guia.csv")
    writer = csv.writer(response)
    writer.writerow(["fecha", "usuario", "consulta", "area", "n_resultados", "regla_principal",
                     "encontro_regla"])
    path = _queries_path()
    if path.exists():
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                writer.writerow([e.get("fecha"), _safe(e.get("usuario", "")), _safe(e.get("consulta", "")),
                                 e.get("area"), e.get("n_resultados"), e.get("regla_principal"),
                                 e.get("encontro_regla")])
    return response
