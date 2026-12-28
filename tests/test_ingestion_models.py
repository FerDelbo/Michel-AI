"""Testes unitários dos modelos de ingestão (não precisam de banco)."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from emporio_agent.config import DATA_DIR
from emporio_agent.ingestion.load_csv import CSV_PREFIX, TABLES, IngestionError, read_rows
from emporio_agent.ingestion.models import Order, Product, Promotion


def test_todos_os_csvs_validam():
    for table, model in TABLES:
        rows = read_rows(DATA_DIR / f"{CSV_PREFIX}{table}.csv", model)
        assert rows, f"{table} vazio"


def test_order_converte_vazios_em_none():
    order = Order.model_validate(
        {
            "order_id": "9",
            "customer_id": "6",
            "order_date": "2026-02-20",
            "status": "confirmed",
            "total_brl": "349.9",
            "payment_method": "credit_6x",
            "tracking_code": "",
            "estimated_delivery": "",
            "notes": "",
        }
    )
    assert order.tracking_code is None
    assert order.estimated_delivery is None
    assert order.total_brl == Decimal("349.9")


@pytest.mark.parametrize("code", ["BR123BR", "XX123456789BR", "BRAB12345678BR"])
def test_order_rejeita_rastreio_fora_do_padrao(code):
    with pytest.raises(ValidationError):
        Order.model_validate(
            {
                "order_id": "1",
                "customer_id": "1",
                "order_date": "2026-01-01",
                "status": "shipped",
                "total_brl": "10",
                "payment_method": "pix",
                "tracking_code": code,
            }
        )


@pytest.mark.parametrize("method", ["credit_13x", "credit_0x", "cash", "PIX"])
def test_order_rejeita_forma_de_pagamento_invalida(method):
    with pytest.raises(ValidationError):
        Order.model_validate(
            {
                "order_id": "1",
                "customer_id": "1",
                "order_date": "2026-01-01",
                "status": "pending",
                "total_brl": "10",
                "payment_method": method,
            }
        )


def test_promotion_converte_is_active():
    promo = Promotion.model_validate(
        {
            "promotion_id": "1",
            "product_id": "1",
            "discount_percent": "10",
            "description": "x",
            "is_active": "0",
        }
    )
    assert promo.is_active is False


def test_product_parseia_specs_json():
    product = Product.model_validate(
        {
            "product_id": "1",
            "category_id": "5",
            "name": "X",
            "description": "",
            "price_brl": "599.9",
            "stock_quantity": "3",
            "status": "active",
            "specs": '{"strings": "nylon"}',
            "created_at": "2021-03-15",
        }
    )
    assert product.specs == {"strings": "nylon"}
    assert product.description is None


def test_read_rows_reune_erros_com_numero_da_linha(tmp_path):
    csv_file = tmp_path / "promotions.csv"
    csv_file.write_text(
        "promotion_id,product_id,discount_percent,description,is_active\n"
        "1,10,10,ok,1\n"
        "2,11,150,desconto impossivel,0\n",
        encoding="utf-8",
    )
    with pytest.raises(IngestionError, match=r"promotions\.csv:3"):
        read_rows(csv_file, Promotion)
