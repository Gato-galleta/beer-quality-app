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
