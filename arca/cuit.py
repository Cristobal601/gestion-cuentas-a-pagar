"""Validación del CUIT sin conexión."""
from __future__ import annotations

import re

PESOS = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)


def normalizar(cuit: str) -> str:
    """Saca guiones, puntos y espacios: 30-71234567-1 -> 30712345671."""
    return re.sub(r"[-.\s]", "", cuit)


def digito_verificador(primeros_diez: str) -> int | None:
    """Dígito que corresponde (módulo 11), o None si esos diez números no admiten ninguno."""
    resto = sum(int(n) * peso for n, peso in zip(primeros_diez, PESOS, strict=True)) % 11
    digito = (11 - resto) % 11
    return None if digito == 10 else digito


def es_valido(cuit: str) -> bool:
    """True si tiene 11 números y el último es el dígito verificador correcto."""
    limpio = normalizar(cuit)
    if not re.fullmatch(r"[0-9]{11}", limpio):
        return False
    return digito_verificador(limpio[:10]) == int(limpio[10])
