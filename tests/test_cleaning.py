import pytest

from emporio_agent.ingestion.cleaning import (
    UNRELIABLE_DESCRIPTION_IDS,
    CleaningError,
    clean_products,
    normalize_specs,
)
from emporio_agent.ingestion.quality import Treatment


def test_strings_material_em_violao():
    specs, applied = normalize_specs({"strings": "nylon"})
    assert specs == {"string_material": "nylon"}
    assert "strings" in applied


def test_strings_quantidade_em_guitarra():
    specs, _ = normalize_specs({"strings": "6"})
    assert specs == {"string_count": 6}


def test_traduz_valores_em_ingles():
    specs, applied = normalize_specs({"strings": "steel", "body": "Mahogany", "color": "Black"})
    assert specs == {"string_material": "aço", "body": "Mogno", "color": "Preto"}
    assert "traducao" in applied


def test_mantem_nomes_de_madeira_e_acabamento():
    raw = {"top": "Sitka Spruce Sólido", "neck": "Maple", "color": "Heritage Cherry Sunburst"}
    specs, applied = normalize_specs(raw)
    assert specs == raw
    assert applied == set()


def test_converte_booleanos_e_numeros():
    specs, _ = normalize_specs(
        {"electronics": "yes", "hardware": "included", "keys": "61", "polyphony": "128"}
    )
    assert specs == {"electronics": True, "hardware_included": True, "keys": 61, "polyphony": 128}


def test_valor_booleano_inesperado_falha():
    with pytest.raises(CleaningError, match="electronics"):
        normalize_specs({"electronics": "talvez"})


def _product(product_id, description="Descrição", specs=None):
    return {"product_id": product_id, "description": description, "specs": specs or {}}


def test_anula_descricao_nao_confiavel_e_preserva_as_demais():
    bad_id = next(iter(UNRELIABLE_DESCRIPTION_IDS))
    products, issues = clean_products([_product(bad_id), _product(81)])
    assert products[0]["description"] is None
    assert products[1]["description"] == "Descrição"
    nulled = next(i for i in issues if i.treatment == Treatment.ANULADO)
    assert nulled.record_ids == (bad_id,)


def test_nao_altera_o_registro_de_entrada():
    original = _product(81, specs={"strings": "nylon"})
    clean_products([original])
    assert original["specs"] == {"strings": "nylon"}


def test_regras_sem_ocorrencia_nao_geram_issue():
    _, issues = clean_products([_product(81, specs={"top": "Spruce"})])
    assert issues == []
