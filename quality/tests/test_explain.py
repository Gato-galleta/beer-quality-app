import json
import os
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase

from quality import explainer

RESULT = {
    "decision": "OBSERVADO", "parameters_without_range": 3,
    "tendencias": {"evaluados": 2, "alertas": 1, "sin_historial": 4},
    "stages": [{
        "label": "Envasado", "decision": "OBSERVADO", "measured": 2, "notes": [],
        "parameters": [
            {"label": "pH", "unit": "", "value": 4.7, "status": "fuera_de_estandar",
             "accept": [3.9, 4.6], "tolerance": [3.8, 4.8]},
            {"label": "O2", "unit": "ppb", "value": 100, "status": "ok",
             "accept": [None, 150], "tolerance": [None, 150]},
        ],
    }],
}
ENV_ON = {"EXPLAIN_USE_LLM": "1", "ANTHROPIC_API_KEY": "llave-de-prueba"}
GOOD = "Conviene observar el lote: el pH midió 4,7, fuera de estándar (3,9 a 4,6). La decisión final es del especialista."


class ExplainerTests(SimpleTestCase):
    def test_sin_llm_usa_plantilla_determinista(self):
        a, b = explainer.explain(RESULT, {}), explainer.explain(RESULT, {})
        self.assertEqual(a, b)
        self.assertEqual(a["fuente"], "plantilla")
        self.assertIn("recomienda observar", a["texto"])
        self.assertIn("decisión final es del especialista", a["texto"])

    def test_no_envia_lote_marca_ni_usuario(self):
        facts = json.dumps(explainer.build_facts(dict(RESULT, marca="Marca X", lote="L-1")))
        self.assertNotIn("Marca X", facts)
        self.assertNotIn("L-1", facts)

    def test_llm_valido_se_acepta(self):
        with mock.patch.object(explainer, "call_llm", return_value=GOOD):
            r = explainer.explain(RESULT, ENV_ON)
        self.assertEqual((r["fuente"], r["texto"]), ("llm", GOOD))

    def test_llm_con_numero_inventado_se_descarta(self):
        with mock.patch.object(explainer, "call_llm", return_value=GOOD.replace("4,7", "9,9")):
            r = explainer.explain(RESULT, ENV_ON)
        self.assertEqual(r["fuente"], "plantilla")
        self.assertIn("números", r["motivo_plantilla"])

    def test_llm_con_otra_recomendacion_se_descarta(self):
        with mock.patch.object(explainer, "call_llm", return_value="Conviene rechazar el lote. pH 4,7."):
            r = explainer.explain(RESULT, ENV_ON)
        self.assertEqual(r["fuente"], "plantilla")

    def test_error_de_red_usa_plantilla(self):
        with mock.patch.object(explainer, "call_llm", side_effect=explainer.ExplainError("sin red")):
            r = explainer.explain(RESULT, ENV_ON)
        self.assertEqual(r["fuente"], "plantilla")

    def test_sin_llave_no_llama_al_llm(self):
        with mock.patch.object(explainer, "call_llm") as call:
            explainer.explain(RESULT, {"EXPLAIN_USE_LLM": "1"})
        call.assert_not_called()

    def test_no_modifica_el_resultado(self):
        before = json.dumps(RESULT, sort_keys=True)
        explainer.explain(RESULT, {})
        self.assertEqual(json.dumps(RESULT, sort_keys=True), before)


class ExplainViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="op", password="clave-de-prueba-123")
        self.client = Client()
        self.client.force_login(self.user)
        # las pruebas nunca deben llamar a un servicio externo
        patcher = mock.patch.dict(os.environ, {"EXPLAIN_USE_LLM": "0"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def analyze(self):
        body = {"envasado": {"ph": 4.4, "alcohol": 5.2}}
        r = self.client.post("/quality/predict/", data=json.dumps(body), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_requiere_sesion(self):
        data = self.analyze()
        r = Client().post(f"/quality/registros/{data['registro']['id']}/explicacion/")
        self.assertEqual(r.status_code, 401)

    def test_registro_inexistente(self):
        self.assertEqual(self.client.post("/quality/registros/9999/explicacion/").status_code, 404)

    def test_genera_guarda_y_no_cambia_la_recomendacion(self):
        data = self.analyze()
        rid = data["registro"]["id"]
        huella = data["registro"]["huella"]
        r = self.client.post(f"/quality/registros/{rid}/explicacion/")
        self.assertEqual(r.status_code, 200)
        e = r.json()["explicacion"]
        self.assertEqual(e["fuente"], "plantilla")
        doc = self.client.get(f"/quality/registros/{rid}.json").json()
        self.assertEqual(doc["explicacion"]["texto"], e["texto"])
        self.assertEqual(doc["decision"], data["decision"])
        self.assertEqual(doc["huella_resultado"], huella)

    def test_se_genera_una_sola_vez(self):
        rid = self.analyze()["registro"]["id"]
        with mock.patch("quality.views.explainer.explain", return_value={"texto": "x", "fuente": "plantilla",
                        "modelo": None, "aviso": "a", "motivo_plantilla": None}) as m:
            self.client.post(f"/quality/registros/{rid}/explicacion/")
            self.client.post(f"/quality/registros/{rid}/explicacion/")
        self.assertEqual(m.call_count, 1)

    def test_solo_post(self):
        rid = self.analyze()["registro"]["id"]
        self.assertEqual(self.client.get(f"/quality/registros/{rid}/explicacion/").status_code, 405)
