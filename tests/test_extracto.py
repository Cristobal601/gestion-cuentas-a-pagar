from datetime import date
from pathlib import Path

import pytest

from conciliacion.configuracion import ErrorConfiguracion, cargar_formato, formato_desde_dict
from conciliacion.extracto import a_centavos, leer_extracto

EJEMPLOS = Path(__file__).resolve().parent.parent / "data" / "ejemplos" / "extractos"


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("-726.000,00", -72_600_000),
        ("1.500.000,00", 150_000_000),
        ("(8.500,00)", -850_000),
        ("6.635,10-", -663_510),
        ("$ 12,5", 1_250),
        ("", 0),
        (None, 0),
        (7756.8, 775_680),
        (1198000, 119_800_000),
    ],
)
def test_a_centavos(valor, esperado):
    assert a_centavos(valor, cargar_formato("banco_prueba_a")) == esperado


def test_a_centavos_rechaza_texto():
    with pytest.raises(ValueError):
        a_centavos("mil pesos", cargar_formato("banco_prueba_a"))


def test_lee_csv_con_una_columna_de_importe():
    movimientos = leer_extracto(EJEMPLOS / "banco_a_distribuidora_2026-11_2026-12.csv", cargar_formato("banco_prueba_a"))
    assert len(movimientos) == 8
    primero = movimientos.iloc[0]
    assert primero["fecha"] == date(2026, 11, 4)
    assert primero["centavos"] == -72_600_000
    assert primero["fila"] == 2
    assert movimientos["centavos"].sum() == 5_791_490  # saldo final - saldo inicial


def test_lee_excel_con_debito_y_credito_y_saltea_titulos_y_totales():
    movimientos = leer_extracto(EJEMPLOS / "banco_b_estudio_2026-10_2026-12.xlsx", cargar_formato("banco_prueba_b"))
    assert len(movimientos) == 9  # la fila "Saldo final" no tiene fecha y se descarta
    assert movimientos.iloc[0]["fila"] == 6  # 4 filas de título + encabezado
    credito = movimientos[movimientos["descripcion"].str.startswith("CREDITO")].iloc[0]
    assert credito["centavos"] == 250_000_000
    assert movimientos.iloc[0]["centavos"] == -119_800_000


def test_columna_faltante_explica_que_columnas_hay(tmp_path):
    archivo = tmp_path / "extracto.csv"
    archivo.write_text("Fecha;Detalle;Importe\n01/12/2026;X;-10,00\n", encoding="utf-8")
    with pytest.raises(ErrorConfiguracion, match="Detalle"):
        leer_extracto(archivo, cargar_formato("banco_prueba_a"))


def test_formato_inexistente_lista_los_disponibles():
    with pytest.raises(ErrorConfiguracion, match="banco_prueba_a"):
        cargar_formato("banco_que_no_existe")


def test_formato_con_importe_y_debito_es_invalido():
    datos = {
        "archivo": {"tipo": "csv"},
        "columnas": {"fecha": "F", "descripcion": "D", "importe": "I", "debito": "Db", "credito": "Cr"},
    }
    with pytest.raises(ErrorConfiguracion):
        formato_desde_dict("mal", datos)
