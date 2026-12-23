"""Aviso cuando un parametro fuera de estandar o de tolerancia no tiene regla de decision (RDD).

Solo informa: no cambia la recomendacion ni el registro del analisis.
"""
from quality.agents import decision_rules

# Area de reglas de decision que corresponde a cada etapa (las demas etapas no tienen RDD cargadas)
RULE_AREA = {"granos": "granos", "bloque_caliente": "cocimiento", "bloque_frio": "filtracion",
             "envasado": "llenadora"}
OUT_OF_RANGE = {"fuera_de_estandar": "fuera de estándar", "fuera_de_rango": "fuera de tolerancia"}


def missing_rdd(result):
    """Lista de {etapa, parametro, motivo} sin regla de decision encontrada."""
    missing = []
    for stage in result.get("stages", []):
        for p in stage.get("parameters", []):
            reason = OUT_OF_RANGE.get(p.get("status"))
            if not reason:
                continue
            area = RULE_AREA.get(stage.get("stage"))
            found = False
            if area:
                try:
                    found = bool(decision_rules.search(f"{p.get('label', '')} {reason}", area=area, limit=1))
                except ValueError:
                    found = False
            if not found:
                missing.append({"etapa": stage.get("label") or stage.get("stage"),
                                "parametro": p.get("label") or p.get("key"), "motivo": reason})
    return missing


def message(missing):
    if not missing:
        return ""
    items = ", ".join(f"{m['parametro']} ({m['etapa']}, {m['motivo']})" for m in missing)
    return f"No se encontró la regla de decisión (RDD) para: {items}. Consulta al especialista o al área de calidad."
