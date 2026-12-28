import pytest

from emporio_agent.validators import (
    normalize_email,
    normalize_phone,
    validate_payment_method,
    validate_tracking_code,
)


@pytest.mark.parametrize(
    "raw",
    [
        "(67) 98432-1098",
        "67 98432-1098",
        "67984321098",
        "(67)98432-1098",
        "+55 (67) 98432-1098",
        "5567984321098",
    ],
)
def test_normalize_phone_formatos_equivalentes(raw):
    assert normalize_phone(raw) == "67984321098"


def test_normalize_phone_fixo_com_10_digitos():
    assert normalize_phone("(67) 3341-4444") == "6733414444"


@pytest.mark.parametrize("raw", ["98432-1098", "123", "", "telefone", "67 98432-10989999"])
def test_normalize_phone_rejeita_invalidos(raw):
    with pytest.raises(ValueError):
        normalize_phone(raw)


@pytest.mark.parametrize(
    "raw", ["pedro.oliveira@jmail.com", "  Pedro.Oliveira@JMAIL.com ", "PEDRO.OLIVEIRA@JMAIL.COM"]
)
def test_normalize_email(raw):
    assert normalize_email(raw) == "pedro.oliveira@jmail.com"


@pytest.mark.parametrize("raw", ["pedro", "pedro@", "@jmail.com", "pedro @jmail.com", ""])
def test_normalize_email_rejeita_invalidos(raw):
    with pytest.raises(ValueError):
        normalize_email(raw)


@pytest.mark.parametrize("raw", ["BRAB1234567BR", "brab1234567br", " BRAB 1234567 BR "])
def test_validate_tracking_code_normaliza(raw):
    assert validate_tracking_code(raw) == "BRAB1234567BR"


@pytest.mark.parametrize("raw", ["BR123BR", "XXAB1234567BR", "BRAB1234567XX", "BRAB12345678BR", ""])
def test_validate_tracking_code_rejeita_invalidos(raw):
    with pytest.raises(ValueError):
        validate_tracking_code(raw)


@pytest.mark.parametrize(
    "method", ["pix", "debit", "boleto", "credit_1x", "credit_6x", "credit_12x"]
)
def test_validate_payment_method_aceita(method):
    assert validate_payment_method(method) == method


@pytest.mark.parametrize("method", ["credit_0x", "credit_13x", "PIX", "cash", "credit_x", ""])
def test_validate_payment_method_rejeita(method):
    with pytest.raises(ValueError):
        validate_payment_method(method)
