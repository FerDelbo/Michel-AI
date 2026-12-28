from decimal import Decimal

import pytest

from emporio_agent.config import DATA_DIR
from emporio_agent.ingestion.checks import (
    check_empty_categories,
    check_order_totals,
    check_shared_emails,
    check_unavailable_product_in_fulfilled_order,
    check_uniform_specs,
)
from emporio_agent.ingestion.load_csv import extract, transform
from emporio_agent.ingestion.quality import Treatment
from emporio_agent.ingestion.report import render_report


def _data(**tables):
    base = {
        "categories": [],
        "products": [],
        "customers": [],
        "promotions": [],
        "orders": [],
        "order_items": [],
    }
    return {**base, **tables}


def _product(pid, category_id=1, price="100", status="active", specs=None):
    return {
        "product_id": pid,
        "category_id": category_id,
        "price_brl": Decimal(price),
        "status": status,
        "specs": specs or {},
    }


def test_total_do_pedido_divergente():
    data = _data(
        products=[_product(1, price="100")],
        orders=[
            {"order_id": 1, "status": "delivered", "total_brl": Decimal("200")},
            {"order_id": 2, "status": "delivered", "total_brl": Decimal("150")},
        ],
        order_items=[
            {"order_id": 1, "product_id": 1, "quantity": 2},
            {"order_id": 2, "product_id": 1, "quantity": 2},
        ],
    )
    issue = check_order_totals(data)
    assert issue.record_ids == (2,)
    assert issue.treatment == Treatment.REGISTRADO


def test_totais_corretos_nao_geram_issue():
    data = _data(
        products=[_product(1, price="100")],
        orders=[{"order_id": 1, "status": "pending", "total_brl": Decimal("100")}],
        order_items=[{"order_id": 1, "product_id": 1, "quantity": 1}],
    )
    assert check_order_totals(data) is None


def test_produto_em_breve_em_pedido_entregue():
    data = _data(
        products=[_product(1, status="coming_soon")],
        orders=[
            {"order_id": 1, "status": "delivered"},
            {"order_id": 2, "status": "pending"},
        ],
        order_items=[
            {"order_id": 1, "product_id": 1, "quantity": 1},
            {"order_id": 2, "product_id": 1, "quantity": 1},
        ],
    )
    # pedido pendente com produto em breve é pré-venda, não inconsistência
    assert check_unavailable_product_in_fulfilled_order(data).record_ids == (1,)


def test_email_compartilhado():
    data = _data(
        customers=[
            {"customer_id": 1, "email": "a@x.com"},
            {"customer_id": 2, "email": "a@x.com"},
            {"customer_id": 3, "email": "b@x.com"},
        ]
    )
    assert check_shared_emails(data).record_ids == (1, 2)


def test_categoria_sem_produtos():
    data = _data(
        categories=[{"category_id": 1, "name": "A"}, {"category_id": 2, "name": "B"}],
        products=[_product(1, category_id=1)],
    )
    assert check_empty_categories(data).record_ids == (2,)


def test_specs_uniformes_ignorando_cor():
    same = {"body": "Ash", "string_count": 4}
    data = _data(
        products=[
            _product(1, category_id=2, specs={**same, "color": "Preto"}),
            _product(2, category_id=2, specs={**same, "color": "Vermelho"}),
            _product(3, category_id=2, specs={**same, "color": "Preto"}),
            _product(4, category_id=1, specs={"body": "Alder"}),
            _product(5, category_id=1, specs={"body": "Mogno"}),
            _product(6, category_id=1, specs={"body": "Alder"}),
        ]
    )
    assert check_uniform_specs(data).record_ids == (1, 2, 3)


def test_specs_uniformes_exige_minimo_de_produtos():
    data = _data(products=[_product(1, specs={"a": 1}), _product(2, specs={"a": 1})])
    assert check_uniform_specs(data) is None


# --- dados reais: o que a auditoria encontrou precisa continuar sendo detectado ---


@pytest.fixture(scope="module")
def real_issues():
    _, issues = transform(extract(DATA_DIR))
    return {i.rule: i for i in issues}


@pytest.mark.parametrize(
    ("rule", "ids"),
    [
        ("descricao_contradiz_nome_ou_specs", (135, 136, 137, 139, 140, 142, 144)),
        ("total_pedido_diverge_dos_itens", (3, 20)),
        ("produto_em_breve_em_pedido_entregue", (3,)),
        ("email_compartilhado_entre_clientes", (11, 43)),
        ("categoria_sem_produtos", (6, 7, 8)),
        ("specs_sem_variacao_na_categoria", tuple(range(135, 145))),
    ],
)
def test_achados_da_auditoria(real_issues, rule, ids):
    assert real_issues[rule].record_ids == ids


def test_relatorio_lista_todas_as_regras(real_issues):
    report = render_report(list(real_issues.values()), {"products": 65})
    for rule in real_issues:
        assert f"`{rule}`" in report
    assert "| products | 65 |" in report
