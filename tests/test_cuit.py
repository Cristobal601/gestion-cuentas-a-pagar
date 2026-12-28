import pytest

from arca.cuit import digito_verificador, es_valido


@pytest.mark.parametrize("cuit", ["30712345671", "30-71234567-1", "20281234561", "27319876540", "33693450239"])
def test_validos(cuit):
    assert es_valido(cuit)


@pytest.mark.parametrize("cuit", ["30712345672", "3071234567", "307123456711", "", "3071234567A", "３０７１２３４５６７１"])
def test_invalidos(cuit):
    assert not es_valido(cuit)


def test_detecta_cualquier_numero_mal_tipeado():
    original = "30712345671"
    for posicion in range(11):
        for numero in "0123456789":
            if numero != original[posicion]:
                assert not es_valido(original[:posicion] + numero + original[posicion + 1:])


def test_si_la_cuenta_da_diez_ningun_digito_sirve():
    base = next(b for n in range(100) if digito_verificador(b := f"20{n:08d}") is None)
    assert not any(es_valido(base + d) for d in "0123456789")
