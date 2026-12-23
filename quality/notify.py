"""Aviso por correo con el resumen de cada analisis de lote.

Solo se envia si el servidor tiene configurada la cuenta de correo (variables de entorno
EMAIL_HOST_USER y EMAIL_HOST_PASSWORD) y el destinatario (ANALYSIS_NOTIFY_TO). Si falta algo,
o si el envio falla, no ocurre nada: el analisis ya quedo guardado y la decision no cambia.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def build_summary(result, record, record_url="", rdd_message=""):
    """Texto del resumen (mismos datos que ve el usuario en pantalla)."""
    lines = [
        f"Analisis #{record.id}" + (f" (lote {record.lot_code})" if record.lot_code else ""),
        f"Recomendacion del sistema: {result.get('decision', '-')}",
    ]
    if record.brand:
        lines.append(f"Marca y formato: {record.brand} {record.package_format}".strip())
    lines.append(f"{result.get('parameters_without_range', 0)} parametros registrados aun no tienen "
                 "rango de aceptacion definido.")
    t = result.get("tendencias")
    if t:
        text = f"Tendencias: con historial suficiente {t.get('evaluados', 0)}, con alerta {t.get('alertas', 0)}"
        if t.get("sin_historial"):
            text += f", aun sin 7 lotes previos {t['sin_historial']}"
        lines.append(text + ".")
    if record_url:
        lines.append(f"Registro JSON: {record_url}")
    if rdd_message:
        lines.append("AVISO: " + rdd_message)
    lines.append("La decision final es del especialista.")
    return "\n".join(lines)


def notify_analysis(result, record, record_url="", rdd_message=""):
    """Envia el resumen. Devuelve True si se envio; nunca lanza excepciones."""
    recipient = getattr(settings, "ANALYSIS_NOTIFY_TO", "")
    if not recipient or not getattr(settings, "EMAIL_HOST_USER", ""):
        return False
    try:
        send_mail(
            subject=f"Decision IA - analisis #{record.id}: {result.get('decision', '')}",
            message=build_summary(result, record, record_url, rdd_message),
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[recipient],
            fail_silently=False,
        )
        return True
    except Exception:  # el correo es un aviso; no debe romper el analisis
        logger.warning("No se pudo enviar el aviso por correo del analisis %s", record.id, exc_info=True)
        return False
