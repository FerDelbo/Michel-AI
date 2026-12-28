"""Normalização e validação de formatos (telefone, e-mail, rastreio, pagamento).

O banco não repete essas regras em CHECK: toda gravação passa por aqui antes.

As mesmas funções são usadas em dois pontos:
  1. na ingestão, antes de gravar no banco (o banco guarda só a forma normalizada);
  2. nas tools, sobre o que o cliente digita no chat, antes de consultar o banco.
Assim "(67) 98432-1098", "67 984321098" e "+55 67 98432-1098" viram "67984321098".
"""

import re

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_TRACKING_RE = re.compile(r"^BR[A-Z0-9]{9}BR$")
_PAYMENT_RE = re.compile(r"^(pix|debit|boleto|credit_([1-9]|1[0-2])x)$")


def normalize_phone(value: str) -> str:
    """Retorna DDD + número, só dígitos (10 ou 11). Remove o código do país (55)."""
    digits = re.sub(r"\D", "", value)
    if len(digits) in (12, 13) and digits.startswith("55"):
        digits = digits[2:]
    if len(digits) not in (10, 11):
        raise ValueError(f"telefone inválido: {value!r} (esperado DDD + número)")
    return digits


def normalize_email(value: str) -> str:
    """Retorna o e-mail sem espaços e em minúsculas."""
    email = value.strip().lower()
    if not _EMAIL_RE.fullmatch(email):
        raise ValueError(f"e-mail inválido: {value!r}")
    return email


def validate_tracking_code(value: str) -> str:
    """Formato da política 5.3: BR + 9 alfanuméricos + BR. Aceita minúsculas e espaços."""
    code = re.sub(r"\s", "", value).upper()
    if not _TRACKING_RE.fullmatch(code):
        raise ValueError(f"código de rastreio fora do padrão: {value!r}")
    return code


def validate_payment_method(value: str) -> str:
    """pix | debit | boleto | credit_Nx, com N de 1 a 12 (cartão em até 12x)."""
    if not _PAYMENT_RE.fullmatch(value):
        raise ValueError(f"forma de pagamento inválida: {value!r}")
    return value
