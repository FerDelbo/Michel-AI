"""Modelos Pydantic das linhas dos CSVs: tipagem e validação antes de ir ao banco.

O banco também valida (CHECK/FK), mas validar aqui dá mensagens de erro melhores
(arquivo + linha) e converte os formatos do CSV (ex.: "" → None, "0"/"1" → bool).
"""

import json
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from emporio_agent.validators import (
    normalize_email,
    normalize_phone,
    validate_payment_method,
    validate_tracking_code,
)


def _empty_to_none(value: Any) -> Any:
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


def _parse_json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def _optional(fn):
    """Aplica o validador só quando há valor (campos opcionais do CSV)."""
    return lambda v: None if v is None else fn(v)


OptStr = Annotated[str | None, BeforeValidator(_empty_to_none)]
OptDate = Annotated[date | None, BeforeValidator(_empty_to_none)]
Money = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]


class _Row(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, frozen=True)


class Category(_Row):
    category_id: int
    name: str
    description: OptStr = None


class Product(_Row):
    product_id: int
    category_id: int
    name: str
    description: OptStr = None
    price_brl: Money
    stock_quantity: int = Field(ge=0)
    status: Literal["active", "discontinued", "coming_soon"]
    specs: Annotated[dict[str, str], BeforeValidator(_parse_json)]
    created_at: date


class Customer(_Row):
    customer_id: int
    name: str
    # normalizados antes de chegar ao banco: "(67) 98432-1098" → "67984321098"
    phone: Annotated[str, AfterValidator(normalize_phone)]
    email: Annotated[str, AfterValidator(normalize_email)]
    city: str


class Promotion(_Row):
    promotion_id: int
    product_id: int
    discount_percent: Decimal = Field(gt=0, lt=100)
    description: str
    is_active: bool  # pydantic aceita "0"/"1"


class Order(_Row):
    order_id: int
    customer_id: int
    order_date: date
    status: Literal["pending", "confirmed", "shipped", "delivered", "cancelled"]
    total_brl: Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]
    payment_method: Annotated[str, AfterValidator(validate_payment_method)]
    tracking_code: Annotated[
        str | None,
        BeforeValidator(_empty_to_none),
        AfterValidator(_optional(validate_tracking_code)),
    ] = None
    estimated_delivery: OptDate = None
    notes: OptStr = None


class OrderItem(_Row):
    order_id: int
    product_id: int
    quantity: int = Field(gt=0)
