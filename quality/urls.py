from django.urls import path
from .views import confirm_view, export_analyses_view, export_queries_view, explain_view, predict_view, record_list_view, record_view, rules_search_view

urlpatterns = [
    path("predict/", predict_view, name="predict"),
    path("reglas/buscar/", rules_search_view, name="rules_search"),
    path("exportar/analisis.csv", export_analyses_view, name="export_analyses"),
    path("exportar/consultas.csv", export_queries_view, name="export_queries"),
    path("registros/", record_list_view, name="record_list"),
    path("registros/<int:record_id>.json", record_view, name="record"),
    path("registros/<int:record_id>/decision/", confirm_view, name="confirm"),
    path("registros/<int:record_id>/explicacion/", explain_view, name="explain"),
]

