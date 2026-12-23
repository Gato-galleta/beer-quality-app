from django.core import mail
from django.test import SimpleTestCase, override_settings

from quality import notify


class FakeRecord:
    id = 7
    lot_code = "L-001"
    brand = ""
    package_format = ""


RESULT = {"decision": "observar", "parameters_without_range": 24,
          "tendencias": {"evaluados": 0, "alertas": 0, "sin_historial": 13}}


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                   EMAIL_HOST_USER="origen@example.com", ANALYSIS_NOTIFY_TO="destino@example.com")
class NotifyTests(SimpleTestCase):
    def test_envia_resumen(self):
        self.assertTrue(notify.notify_analysis(RESULT, FakeRecord(), "http://x/r.json"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("24 parametros", mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].to, ["destino@example.com"])

    @override_settings(ANALYSIS_NOTIFY_TO="")
    def test_sin_destinatario_no_envia(self):
        self.assertFalse(notify.notify_analysis(RESULT, FakeRecord()))
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(EMAIL_BACKEND="nada.que.no.existe")
    def test_falla_no_lanza(self):
        self.assertFalse(notify.notify_analysis(RESULT, FakeRecord()))


class RddCheckTests(SimpleTestCase):
    def test_etapa_sin_area_avisa_sin_rdd(self):
        from quality import rdd_check
        result = {"stages": [{"stage": "agua", "label": "Agua",
                              "parameters": [{"key": "ph", "label": "pH", "status": "fuera_de_rango"},
                                             {"key": "x", "label": "X", "status": "dentro_de_estandar"}]}]}
        missing = rdd_check.missing_rdd(result)
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0]["parametro"], "pH")
        self.assertIn("No se encontró la regla de decisión", rdd_check.message(missing))
        self.assertEqual(rdd_check.message([]), "")


class ExportsTests(SimpleTestCase):
    def test_safe_evita_formulas(self):
        from quality import exports
        self.assertEqual(exports._safe("=1+1"), "'=1+1")
        self.assertEqual(exports._safe("lote A"), "lote A")

    def test_registra_consulta_en_archivo(self):
        import json, tempfile
        from pathlib import Path
        from quality import exports
        with tempfile.TemporaryDirectory() as tmp, override_settings(ANALYSIS_LOG_DIR=Path(tmp)):
            exports.log_guide_query(None, "o2 alto", "llenadora", [{"id": "R1"}])
            line = (Path(tmp) / exports.QUERIES_FILE).read_text(encoding="utf-8").strip()
            entry = json.loads(line)
            self.assertEqual(entry["regla_principal"], "R1")
            self.assertTrue(entry["encontro_regla"])
