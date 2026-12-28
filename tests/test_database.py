"""Testes de integração contra o Postgres populado.

Pulados automaticamente se o banco não estiver acessível.
Rodar antes:  docker compose up -d && python -m emporio_agent.ingestion.load_csv
"""

from decimal import Decimal

import psycopg
import pytest

from emporio_agent.db.connection import get_connection
from emporio_agent.ingestion.cleaning import UNRELIABLE_DESCRIPTION_IDS


@pytest.fixture(scope="module")
def conn():
    try:
        with get_connection(with_vector=False) as c:
            c.execute("SELECT 1 FROM products LIMIT 1")
            yield c
    except psycopg.Error as exc:
        pytest.skip(f"banco indisponível ou não populado: {exc}")


def scalar(conn, sql, *params):
    return conn.execute(sql, params).fetchone()[0]


@pytest.mark.parametrize(
    ("table", "expected"),
    [
        ("categories", 9),
        ("products", 65),
        ("customers", 50),
        ("promotions", 25),
        ("orders", 20),
        ("order_items", 22),
    ],
)
def test_contagem_de_linhas(conn, table, expected):
    assert scalar(conn, f"SELECT count(*) FROM {table}") == expected


def test_view_catalogo_cobre_todos_os_produtos(conn):
    assert scalar(conn, "SELECT count(*) FROM vw_catalogo") == 65


def test_pix_nao_acumula_com_promocao(conn):
    """Política 6.2: desconto do PIX não se aplica sobre preço promocional."""
    sql = """
        SELECT count(*) FROM vw_catalogo
        WHERE promo_price IS NOT NULL AND pix_price IS NOT NULL
    """
    assert scalar(conn, sql) == 0


def test_preco_pix_e_5_porcento_sem_promocao(conn):
    # Takamine GD20 (id 95): R$ 2199,00 sem promoção ativa
    row = conn.execute(
        "SELECT list_price, promo_price, pix_price FROM vw_catalogo WHERE product_id = 95"
    ).fetchone()
    assert row == (Decimal("2199.00"), None, Decimal("2089.05"))


def test_preco_promocional(conn):
    # Taylor 110e (id 94): R$ 5999,00 com 8% ativo
    row = conn.execute(
        "SELECT promo_price, pix_price FROM vw_catalogo WHERE product_id = 94"
    ).fetchone()
    assert row == (Decimal("5519.08"), None)


def test_promocoes_inativas_nao_aparecem_no_catalogo(conn):
    active = scalar(conn, "SELECT count(*) FROM promotions WHERE is_active")
    in_view = scalar(conn, "SELECT count(*) FROM vw_catalogo WHERE discount_percent IS NOT NULL")
    assert active == in_view == 4


@pytest.mark.parametrize(
    ("product_id", "availability"),
    [(95, "disponivel"), (96, "esgotado"), (113, "descontinuado"), (130, "em_breve")],
)
def test_disponibilidade(conn, product_id, availability):
    assert (
        scalar(conn, "SELECT availability FROM vw_catalogo WHERE product_id = %s", product_id)
        == availability
    )


def test_descricoes_nao_confiaveis_anuladas(conn):
    rows = conn.execute("SELECT product_id FROM products WHERE description IS NULL").fetchall()
    assert {r[0] for r in rows} == UNRELIABLE_DESCRIPTION_IDS


def test_nenhuma_descricao_restante_cita_marca_errada(conn):
    # o produto 135 (Music Man) era descrito como "Fender Jazz Bass"
    fender = conn.execute("SELECT name FROM products WHERE description ILIKE '%fender%'").fetchall()
    assert all("Fender" in name for (name,) in fender)


def test_identidade_gravada_normalizada(conn):
    # cliente 3 no CSV: (67) 98432-1098 / pedro.oliveira@jmail.com
    row = conn.execute("SELECT phone, email FROM customers WHERE customer_id = 3").fetchone()
    assert row == ("67984321098", "pedro.oliveira@jmail.com")


def test_specs_normalizadas_no_banco(conn):
    # Yamaha F310 (87): "strings": "steel" no CSV → material em português
    specs = scalar(conn, "SELECT specs FROM products WHERE product_id = 87")
    assert specs["string_material"] == "aço"
    assert specs["electronics"] is False
    assert "strings" not in specs


def test_specs_filtraveis_por_tipo(conn):
    eletroacusticos = scalar(
        conn, "SELECT count(*) FROM products WHERE (specs->>'electronics')::boolean"
    )
    seis_cordas = scalar(
        conn, "SELECT count(*) FROM products WHERE (specs->>'string_count')::int = 6"
    )
    assert eletroacusticos > 0 and seis_cordas == 5
