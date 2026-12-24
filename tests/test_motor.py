from datetime import date

import pandas as pd

from conciliacion.configuracion import cargar_formato
from conciliacion.motor import REGLA_CUIT, REGLA_IMPORTE_FECHA, REGLA_REFERENCIA, conciliar


def movimientos(*filas):
    """filas: (fecha, descripcion, importe en pesos)"""
    return pd.DataFrame(
        [
            {"fila": n, "fecha": f, "descripcion": d, "referencia": "", "centavos": round(i * 100), "importe": i}
            for n, (f, d, i) in enumerate(filas, start=2)
        ]
    )


def pagos(*filas):
    """filas: (pago_id, fecha, importe en pesos, referencia, cuits)"""
    return pd.DataFrame(
        [
            {"pago_id": p, "fecha": f, "centavos": round(i * 100), "medio": "transferencia",
             "referencia": r, "cuits": c, "proveedores": "Proveedor", "importe": i}
            for p, f, i, r, c in filas
        ]
    )


def test_referencia_e_importe():
    r = conciliar(
        movimientos((date(2026, 11, 5), "TRANSF. MULTIPLE OP-0002", -379850)),
        pagos((2, date(2026, 11, 5), 379850, "OP-0002", "")),
    )
    assert r.conciliados["regla"].tolist() == [REGLA_REFERENCIA]
    assert r.pagos_sin_movimiento.empty and r.movimientos_sin_pago.empty


def test_referencia_no_confunde_op_0001_con_op_00012():
    r = conciliar(
        movimientos((date(2026, 11, 5), "TRANSF. OP-00012", -100)),
        pagos((1, date(2026, 11, 5), 100, "OP-0001", "")),
        tolerancia_dias=0,
    )
    # No es la referencia: lo empareja la regla más débil, por importe y fecha.
    assert r.conciliados["regla"].tolist() == [REGLA_IMPORTE_FECHA]


def test_referencia_igual_con_importe_distinto_va_a_revisar():
    r = conciliar(
        movimientos((date(2026, 12, 10), "TRANSF. OP-0005", -230000)),
        pagos((9, date(2026, 12, 10), 203000, "OP-0005", "")),
    )
    assert r.conciliados.empty
    assert len(r.a_revisar) == 1
    assert r.a_revisar.iloc[0]["diferencia"] == 27000


def test_cuit_con_guiones():
    r = conciliar(
        movimientos((date(2026, 11, 30), "TRANSF. A 30-70999000-0", -36300)),
        pagos((7, date(2026, 11, 30), 36300, "OP-0004", "30709990000")),
    )
    assert r.conciliados["regla"].tolist() == [REGLA_CUIT]


def test_importe_y_fecha_respeta_la_tolerancia():
    mov = movimientos((date(2026, 11, 11), "TRANSFERENCIA INMEDIATA", -1198000))
    pago = pagos((6, date(2026, 11, 10), 1198000, "OP-0003", ""))
    assert conciliar(mov, pago, tolerancia_dias=1).conciliados["dias"].tolist() == [1]
    assert conciliar(mov, pago, tolerancia_dias=0).conciliados.empty


def test_importe_y_fecha_ambiguo_no_adivina():
    r = conciliar(
        movimientos(
            (date(2026, 12, 1), "TRANSFERENCIA", -50000),
            (date(2026, 12, 2), "TRANSFERENCIA", -50000),
        ),
        pagos((1, date(2026, 12, 1), 50000, "", "")),
    )
    assert r.conciliados.empty
    assert "Más de un emparejamiento" in r.pagos_sin_movimiento.iloc[0]["observacion"]
    assert len(r.movimientos_sin_pago) == 2


def test_cada_movimiento_se_usa_una_sola_vez():
    r = conciliar(
        movimientos((date(2026, 12, 1), "TRANSF. OP-0001", -50000)),
        pagos((1, date(2026, 12, 1), 50000, "OP-0001", ""), (2, date(2026, 12, 1), 50000, "", "")),
    )
    assert r.conciliados["pago_id"].tolist() == [1]
    assert r.pagos_sin_movimiento["pago_id"].tolist() == [2]


def test_creditos_nunca_se_emparejan_con_pagos():
    r = conciliar(
        movimientos((date(2026, 12, 1), "ACREDITACION", 50000)),
        pagos((1, date(2026, 12, 1), 50000, "", "")),
    )
    assert r.conciliados.empty


def test_clasificacion_por_reglas_del_banco():
    formato = cargar_formato("banco_prueba_a")
    r = conciliar(
        movimientos(
            (date(2026, 11, 10), "COMISION MANTENIMIENTO CUENTA", -8500),
            (date(2026, 11, 30), "IMP. LEY 25413 S/DEBITOS", -6635.10),
            (date(2026, 12, 15), "DEBITO AUTOMATICO SEGURO", -45000),
        ),
        pagos(),
        reglas=formato.reglas,
    )
    tabla = r.movimientos_sin_pago
    assert tabla["categoria"].tolist() == [
        "Gasto bancario",
        "Impuesto a los débitos y créditos",
        "Débito sin identificar",
    ]
    assert tabla["requiere_revision"].tolist() == [False, False, True]
    assert r.resumen().attrs["porcentaje_automatico"] == 2 / 3
