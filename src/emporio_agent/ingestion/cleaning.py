"""Etapa de limpeza: corrige defeitos de dados com correção segura e determinística.

Só entra aqui o que é DEFEITO de dado. Situações de negócio (produto descontinuado,
promoção expirada, estoque zerado) são mantidas intactas: quem lida com elas é o agente.
"""

from typing import Any

from emporio_agent.ingestion.quality import Issue, Severity, Treatment

# Produtos cuja descrição contradiz o nome e/ou as specs (ex.: "Music Man Bass 1X" descrito
# como "Fender Jazz Bass"). Curado manualmente: a detecção por marca dava falsos positivos.
UNRELIABLE_DESCRIPTION_IDS = frozenset({135, 136, 137, 139, 140, 142, 144})

# Valores de specs em inglês que convivem com o equivalente em português no mesmo catálogo
# (ex.: "Mahogany" nas guitarras e "Mogno" nos violões). Padronizamos em português, a língua
# do cliente. Nomes de madeira de uso corrente no Brasil (Spruce, Maple, Alder) e nomes de
# acabamento (Heritage Cherry Sunburst) são mantidos.
VALUE_TRANSLATIONS = {
    "Mahogany": "Mogno",
    "Tropical Mahogany": "Mogno Tropical",
    "Mahogany/Maple": "Mogno/Maple",
    "steel": "aço",
    "Black": "Preto",
    "Blue": "Azul",
    "Red": "Vermelho",
    "Wine Red": "Vinho",
    "Synthesizer": "Sintetizador",
}

# Chaves com conjunto fechado de valores → booleano (filtro: specs->>'electronics' = 'true')
BOOLEAN_KEYS = {
    "electronics": {"yes": True, "no": False},
    "hardware_included": {"included": True},
}
RENAMED_KEYS = {"hardware": "hardware_included"}
INTEGER_KEYS = {"keys", "pieces", "polyphony", "string_count"}


class CleaningError(ValueError):
    pass


def normalize_specs(specs: dict[str, str]) -> tuple[dict[str, Any], set[str]]:
    """Padroniza as specs de um produto. Retorna (specs limpas, tipos de correção aplicados).

    - "strings" tem dois significados no CSV: material em violões/ukuleles ("nylon") e
      quantidade em guitarras/baixos ("6"). Vira "string_material" ou "string_count".
    - valores em inglês com equivalente em português são traduzidos;
    - booleanos e números deixam de ser texto.
    """
    cleaned: dict[str, Any] = {}
    applied: set[str] = set()

    for raw_key, raw_value in specs.items():
        key, value = RENAMED_KEYS.get(raw_key, raw_key), raw_value.strip()

        if key == "strings":
            key = "string_count" if value.isdigit() else "string_material"
            applied.add("strings")

        if value in VALUE_TRANSLATIONS:
            value = VALUE_TRANSLATIONS[value]
            applied.add("traducao")

        if key in BOOLEAN_KEYS:
            mapping = BOOLEAN_KEYS[key]
            if value not in mapping:
                raise CleaningError(f"valor inesperado para {raw_key!r}: {raw_value!r}")
            value = mapping[value]
        elif key in INTEGER_KEYS:
            value = int(value)

        cleaned[key] = value

    return cleaned, applied


def clean_products(products: list[dict]) -> tuple[list[dict], list[Issue]]:
    """Aplica as regras de limpeza aos produtos já validados."""
    cleaned, nulled, translated, split_strings = [], [], [], []

    for product in products:
        record = dict(product)
        record["specs"], applied = normalize_specs(product["specs"])
        if "traducao" in applied:
            translated.append(product["product_id"])
        if "strings" in applied:
            split_strings.append(product["product_id"])
        if product["product_id"] in UNRELIABLE_DESCRIPTION_IDS:
            record["description"] = None
            nulled.append(product["product_id"])
        cleaned.append(record)

    issues = [
        Issue(
            rule="descricao_contradiz_nome_ou_specs",
            severity=Severity.ALTA,
            treatment=Treatment.ANULADO,
            table="products",
            record_ids=tuple(sorted(nulled)),
            detail="A descrição cita outra marca ou outras especificações. Mantê-la faria a "
            "busca e o agente informarem dados errados (política 7.1).",
            examples=('135 "Music Man Bass 1X" descrito como "Fender Jazz Bass"',),
        ),
        Issue(
            rule="specs_valores_em_ingles",
            severity=Severity.BAIXA,
            treatment=Treatment.CORRIGIDO,
            table="products",
            record_ids=tuple(sorted(translated)),
            detail="Valores em inglês convivem com o equivalente em português "
            '("Mahogany"/"Mogno", "Black"/"Preto", "steel"/"Aço" no nome). '
            "Padronizados em português.",
        ),
        Issue(
            rule="specs_strings_ambiguo",
            severity=Severity.MEDIA,
            treatment=Treatment.CORRIGIDO,
            table="products",
            record_ids=tuple(sorted(split_strings)),
            detail='"strings" é o material das cordas em violões/ukuleles e a quantidade em '
            'guitarras/baixos. Separado em "string_material" e "string_count".',
        ),
    ]
    return cleaned, [i for i in issues if i.record_ids]
