from datetime import date

import pandas as pd
import pytest
from openpyxl import load_workbook

from conciliacion.excel import escribir_excel
from conciliacion.motor import conciliar
from conciliacion.planilla import Aprobado, ErrorPlanilla, leer_planilla, tiene_aprobaciones, verificar

FECHA = date(2026, 11, 5)
CONTROL = {"empresa_id": 1, "cuenta_id": 1, "formato": "banco_prueba_a", "extracto": "x.csv", "sha256": "abc"}
MOVIMIENTOS = pd.DataFrame(
    [
        {"fila": 2, "fecha": FECHA, "descripcion": "TRANSF. OP-0001", "referencia": "11", "centavos": -10010, "importe": -100.1},
        {"fila": 3, "fecha": FECHA, "descripcion": "TRANSF. OP-0002", "referencia": "12", "centavos": -20000, "importe": -200.0},
    ]
)
PAGOS = pd.DataFrame(
    [
        {"pago_id": 7, "fecha": FECHA, "centavos": 10010, "medio": "transferencia", "referencia": "OP-0001", "cuits": "", "proveedores": "P"},
        {"pago_id": 8, "fecha": FECHA, "centavos": 20000, "medio": "transferencia", "referencia": "OP-0002", "cuits": "", "proveedores": "P"},
    ]
)


@pytest.fixture
def planilla(tmp_path):
    return escribir_excel(conciliar(MOVIMIENTOS, PAGOS), tmp_path / "p.xlsx", {"Empresa": "E"}, CONTROL)


def editar(ruta, celdas):
    libro = load_workbook(ruta)
    for celda, valor in celdas.items():
        libro["Conciliados"][celda] = valor
    libro.save(ruta)


def test_sin_marcar_no_aprueba_nada(planilla):
    control, aprobados = leer_planilla(planilla)
    assert control == CONTROL
    assert aprobados == []
    assert not tiene_aprobaciones(planilla)


def test_solo_toma_las_filas_con_si(planilla):
    editar(planilla, {"A2": "Sí", "A3": "No"})
    _, aprobados = leer_planilla(planilla)
    assert aprobados == [Aprobado(2, 7, FECHA, -10010)]
    assert tiene_aprobaciones(planilla)


def test_marca_desconocida_es_error(planilla):
    editar(planilla, {"A2": "quizás"})
    with pytest.raises(ErrorPlanilla, match="Sí o No"):
        leer_planilla(planilla)


def test_archivo_sin_hoja_de_control_es_error(planilla):
    libro = load_workbook(planilla)
    del libro["Control"]
    libro.save(planilla)
    with pytest.raises(ErrorPlanilla, match="generala de nuevo"):
        leer_planilla(planilla)


def test_verificar_usa_los_datos_del_extracto():
    pares = verificar([Aprobado(2, 7, FECHA, -10010)], MOVIMIENTOS, {7: 10010})
    assert [(p["pago_id"], p["descripcion"], p["centavos"]) for p in pares] == [(7, "TRANSF. OP-0001", -10010)]


@pytest.mark.parametrize(
    "aprobados, pagos, mensaje",
    [
        ([Aprobado(2, 7, FECHA, -99999)], {7: 10010}, "no coincide con el extracto"),
        ([Aprobado(99, 7, FECHA, -10010)], {7: 10010}, "no existe en el extracto"),
        ([Aprobado(2, 7, FECHA, -10010)], {}, "no existe en esa cuenta"),
        ([Aprobado(2, 7, FECHA, -10010)], {7: 5}, "importe del pago"),
        ([Aprobado(2, 7, FECHA, -10010)] * 2, {7: 10010}, "dos veces"),
    ],
)
def test_verificar_rechaza(aprobados, pagos, mensaje):
    with pytest.raises(ErrorPlanilla, match=mensaje):
        verificar(aprobados, MOVIMIENTOS, pagos)
