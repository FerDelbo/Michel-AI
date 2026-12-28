"""Etapa de checagem: detecta inconsistências SEM correção segura.

Nada é alterado aqui. Cada regra devolve um Issue "registrado", que entra no relatório
de qualidade e orienta como o agente deve se comportar (ex.: nunca recalcular o total
de um pedido a partir dos preços atuais).
"""

import json
from collections import defaultdict
from collections.abc import Callable
from decimal import Decimal

from emporio_agent.ingestion.quality import Issue, Severity, Treatment

Data = dict[str, list[dict]]


def check_order_totals(data: Data) -> Issue | None:
    price = {p["product_id"]: p["price_brl"] for p in data["products"]}
    items_total: dict[int, Decimal] = defaultdict(Decimal)
    for item in data["order_items"]:
        items_total[item["order_id"]] += item["quantity"] * price[item["product_id"]]

    diverging, examples = [], []
    for order in data["orders"]:
        expected = items_total[order["order_id"]]
        if order["total_brl"] != expected:
            diverging.append(order["order_id"])
            examples.append(
                f"pedido {order['order_id']}: total {order['total_brl']} × itens {expected}"
            )
    if not diverging:
        return None
    return Issue(
        rule="total_pedido_diverge_dos_itens",
        severity=Severity.MEDIA,
        treatment=Treatment.REGISTRADO,
        table="orders",
        record_ids=tuple(diverging),
        detail="O total não bate com a soma dos itens a preço atual, e order_items não guarda "
        "o preço unitário. Suposição: total_brl é o valor efetivamente cobrado. "
        "O agente informa o total_brl e nunca recalcula.",
        examples=tuple(examples),
    )


def check_unavailable_product_in_fulfilled_order(data: Data) -> Issue | None:
    status = {p["product_id"]: p["status"] for p in data["products"]}
    fulfilled = {o["order_id"] for o in data["orders"] if o["status"] in ("shipped", "delivered")}
    hits = sorted(
        {
            i["order_id"]
            for i in data["order_items"]
            if i["order_id"] in fulfilled and status[i["product_id"]] == "coming_soon"
        }
    )
    if not hits:
        return None
    return Issue(
        rule="produto_em_breve_em_pedido_entregue",
        severity=Severity.BAIXA,
        treatment=Treatment.REGISTRADO,
        table="orders",
        record_ids=tuple(hits),
        detail="Pedido enviado/entregue contém produto hoje 'coming_soon'. Suposição: o "
        "status reflete o catálogo atual (novo lote) e não invalida pedidos antigos.",
    )


def check_shared_emails(data: Data) -> Issue | None:
    by_email: dict[str, list[int]] = defaultdict(list)
    for customer in data["customers"]:
        by_email[customer["email"]].append(customer["customer_id"])
    shared = {e: ids for e, ids in by_email.items() if len(ids) > 1}
    if not shared:
        return None
    return Issue(
        rule="email_compartilhado_entre_clientes",
        severity=Severity.MEDIA,
        treatment=Treatment.REGISTRADO,
        table="customers",
        record_ids=tuple(sorted(i for ids in shared.values() for i in ids)),
        detail="Provável cadastro duplicado. O e-mail não é único no schema; a validação de "
        "identidade compara com o cliente DO PEDIDO, então não há ambiguidade.",
        examples=tuple(f"{e}: clientes {ids}" for e, ids in shared.items()),
    )


def check_empty_categories(data: Data) -> Issue | None:
    used = {p["category_id"] for p in data["products"]}
    empty = sorted(c["category_id"] for c in data["categories"] if c["category_id"] not in used)
    if not empty:
        return None
    names = {c["category_id"]: c["name"] for c in data["categories"]}
    return Issue(
        rule="categoria_sem_produtos",
        severity=Severity.BAIXA,
        treatment=Treatment.REGISTRADO,
        table="categories",
        record_ids=tuple(empty),
        detail="O manual diz que a loja vende esses instrumentos. Suposição: catálogo parcial. "
        "O agente não afirma que a loja não trabalha com a categoria.",
        examples=tuple(names[c] for c in empty),
    )


def check_uniform_specs(data: Data, min_products: int = 3) -> Issue | None:
    """Categoria em que todos os produtos têm specs idênticas (ignorando a cor)."""
    by_category: dict[int, list[dict]] = defaultdict(list)
    for product in data["products"]:
        by_category[product["category_id"]].append(product)

    ids, examples = [], []
    for category_id, products in sorted(by_category.items()):
        signatures = {
            tuple(sorted((k, str(v)) for k, v in p["specs"].items() if k != "color"))
            for p in products
        }
        if len(products) >= min_products and len(signatures) == 1:
            ids.extend(p["product_id"] for p in products)
            sample = {k: v for k, v in products[0]["specs"].items() if k != "color"}
            examples.append(f"categoria {category_id}: {json.dumps(sample, ensure_ascii=False)}")
    if not ids:
        return None
    return Issue(
        rule="specs_sem_variacao_na_categoria",
        severity=Severity.MEDIA,
        treatment=Treatment.REGISTRADO,
        table="products",
        record_ids=tuple(sorted(ids)),
        detail="Todos os produtos da categoria têm specs idênticas, o que sugere valores de "
        "preenchimento. Sem correção segura: o agente deve evitar afirmar esses detalhes "
        "como diferencial de um produto.",
        examples=tuple(examples),
    )


CHECKS: list[Callable[[Data], Issue | None]] = [
    check_order_totals,
    check_unavailable_product_in_fulfilled_order,
    check_shared_emails,
    check_empty_categories,
    check_uniform_specs,
]


def run_checks(data: Data) -> list[Issue]:
    return [issue for check in CHECKS if (issue := check(data)) is not None]
