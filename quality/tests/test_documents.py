import json
import tempfile
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase

from quality.agents import documents

DATA = {"documentos": [
    {"id": "sgo-1", "codigo": "SGO-1", "titulo": "Regla de cocimiento", "tema": "Cocimiento", "area": "Elaboración",
     "vigente": "1 de agosto de 2025", "paginas": [
         {"texto": "Criterios de decisión", "tablas": [[["Control", "Acción"], ["pH macerado", "Verificar pHmetro"]]]},
         {"texto": "", "tablas": [[["Control", "Acción"], ["Tiempo", "Ajustar rampa"]]]}]},
    {"id": "sgo-2", "codigo": "SGO-2", "titulo": "Empacadora", "tema": "Empacadora", "area": "Envasado",
     "vigente": "25 de agosto de 2025", "paginas": [{"texto": "Etiqueta arrugada", "tablas": []}]},
]}


def _with_file(data):
    tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump(data, tmp)
    tmp.close()
    return mock.patch.dict("os.environ", {"RDD_DOCUMENTS_FILE": tmp.name})


class DocumentsModuleTests(SimpleTestCase):
    def test_sin_archivo_no_falla(self):
        with mock.patch.dict("os.environ", {"RDD_DOCUMENTS_FILE": "/no/existe.json"}):
            self.assertEqual(documents.documents(), [])
            self.assertEqual(documents.search("ph"), [])

    def test_busqueda_sin_tildes_y_en_tablas(self):
        with _with_file(DATA):
            r = documents.search("PH macerado")
            self.assertEqual([(x["id"], x["pagina"]) for x in r], [("sgo-1", 1)])
            self.assertEqual(documents.search("decision")[0]["id"], "sgo-1")

    def test_busqueda_vacia_o_corta(self):
        with _with_file(DATA):
            self.assertEqual(documents.search("   "), [])
            self.assertEqual(documents.search("a"), [])

    def test_lista_y_get(self):
        with _with_file(DATA):
            self.assertEqual([d["paginas"] for d in documents.listing()], [2, 1])
            self.assertIsNone(documents.get("otro"))


class DocumentsViewTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_requiere_sesion(self):
        self.assertEqual(self.client.get("/documentos/").status_code, 302)

    def test_lista_lector_y_busqueda(self):
        get_user_model().objects.create_user("u", password="x-pass-123")
        self.client.login(username="u", password="x-pass-123")
        with _with_file(DATA):
            self.assertContains(self.client.get("/documentos/"), "Cocimiento")
            self.assertContains(self.client.get("/documentos/?doc=sgo-1&p=2"), "Ajustar rampa")
            self.assertContains(self.client.get("/documentos/?doc=sgo-1&p=99"), "Ajustar rampa")  # pagina acotada
            self.assertContains(self.client.get("/documentos/?q=etiqueta"), "Empacadora")
            self.assertContains(self.client.get("/documentos/?q=zzzz"), "No hay páginas")

    def test_sin_archivo_muestra_aviso(self):
        get_user_model().objects.create_user("u", password="x-pass-123")
        self.client.login(username="u", password="x-pass-123")
        with mock.patch.dict("os.environ", {"RDD_DOCUMENTS_FILE": "/no/existe.json"}):
            self.assertContains(self.client.get("/documentos/"), "No hay documentos cargados")
