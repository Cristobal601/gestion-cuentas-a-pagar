"""Valida los CUIT de los proveedores de una empresa.

Uso:
    python -m arca --probar-conexion           # estado del padrón, sin certificado
    python -m arca --empresa 1 --sin-conexion  # solo el dígito verificador
    python -m arca --empresa 1                 # consulta ARCA y muestra, no guarda
    python -m arca --empresa 1 --guardar       # además actualiza estado_arca

Usa DATABASE_URL_ARCA. Termina con código 0 si todo está bien, 2 si hay proveedores
para revisar y 1 si hubo un error (en ese caso no guarda nada).
"""
from __future__ import annotations

import argparse
import sys

from sqlalchemy.exc import SQLAlchemyError

from conciliacion.base_datos import crear_motor

from .base_datos import guardar_estado, obtener_proveedores
from .configuracion import cargar_credenciales, exigir_homologacion
from .cuit import es_valido
from .padron import SERVICIO, Consulta, consultar, estado_servicio
from .wsaa import obtener_ticket

INVALIDO = "dígito inválido"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="arca", description="Valida CUIT de proveedores contra ARCA (homologación).")
    parser.add_argument("--empresa", type=int, help="id de la empresa")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--probar-conexion", action="store_true", help="consulta si el padrón está funcionando")
    modo.add_argument("--sin-conexion", action="store_true", help="valida solo el dígito verificador")
    modo.add_argument("--guardar", action="store_true", help="guarda el resultado en la base")
    args = parser.parse_args(argv)
    if not args.probar_conexion and args.empresa is None:
        parser.error("falta --empresa")

    try:
        if args.probar_conexion:
            exigir_homologacion()
            partes = estado_servicio()
            print("Padrón A13 (homologación): " + ", ".join(f"{k} {v}" for k, v in partes.items()))
            return 0 if set(partes.values()) == {"OK"} else 1

        motor = crear_motor("DATABASE_URL_ARCA")
        empresa, proveedores = obtener_proveedores(motor, args.empresa)
        credenciales = ticket = None
        if not args.sin_conexion and any(es_valido(p["cuit"]) for p in proveedores):
            credenciales = cargar_credenciales()
            ticket = obtener_ticket(SERVICIO, credenciales)

        resultados = []
        for proveedor in proveedores:
            if not es_valido(proveedor["cuit"]):
                consulta = Consulta(INVALIDO)  # no se gasta una consulta en un CUIT mal escrito
            elif ticket is None:
                consulta = Consulta("dígito correcto")
            else:
                consulta = consultar(proveedor["cuit"], ticket, credenciales.cuit_representada)
            resultados.append((proveedor, consulta))

        if args.guardar:
            with motor.begin() as conexion:  # todo o nada
                for proveedor, consulta in resultados:
                    if consulta.estado != INVALIDO:
                        guardar_estado(conexion, args.empresa, proveedor["id"], proveedor["cuit"], consulta.estado)
    except SQLAlchemyError as error:
        print(f"Error de base de datos, no se guardó nada: {getattr(error, 'orig', None) or error}", file=sys.stderr)
        return 1
    except (LookupError, OSError, RuntimeError) as error:
        aviso = "Error, no se guardó nada" if args.guardar else "Error"
        print(f"{aviso}: {error}", file=sys.stderr)
        return 1

    print(empresa)
    for proveedor, consulta in resultados:
        print(f"  {proveedor['cuit']}  {proveedor['razon_social'][:32]:<32}  {consulta.estado:<15}  {consulta.nombre}".rstrip())
    revisar = sum(c.estado not in ("activo", "dígito correcto") for _, c in resultados)
    print(f"Proveedores: {len(resultados)}. Para revisar: {revisar}.{' Guardado.' if args.guardar else ''}")
    return 2 if revisar else 0


if __name__ == "__main__":
    sys.exit(main())
