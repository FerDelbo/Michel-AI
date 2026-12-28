"""Ingestão dos CSVs de data/ no PostgreSQL.

Recria o schema (db/schema.sql) e carrega todas as tabelas numa única transação:
se qualquer linha falhar na validação, nada é gravado.

Uso:  uv run python -m emporio_agent.ingestion.load_csv
"""

import csv
import sys
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ValidationError

from emporio_agent.config import DATA_DIR, PROJECT_ROOT
from emporio_agent.db.connection import get_connection
from emporio_agent.ingestion.models import (
    Category,
    Customer,
    Order,
    OrderItem,
    Product,
    Promotion,
)

SCHEMA_FILE = PROJECT_ROOT / "db" / "schema.sql"
CSV_PREFIX = "desafio_tecnico_ai_eng - "

# Produtos cuja descrição contradiz o nome e/ou as specs (ex.: "Music Man Bass 1X" descrito
# como "Fender Jazz Bass"). A descrição é anulada na carga para não contaminar a busca nem as
# respostas do agente; o CSV original segue intacto. Motivo de cada id em docs/DATA_NOTES.md.
UNRELIABLE_DESCRIPTION_IDS = frozenset({135, 136, 137, 139, 140, 142, 144})

# ordem respeita as foreign keys
TABLES: list[tuple[str, type[BaseModel]]] = [
    ("categories", Category),
    ("products", Product),
    ("customers", Customer),
    ("promotions", Promotion),
    ("orders", Order),
    ("order_items", OrderItem),
]


class IngestionError(Exception):
    pass


def read_rows[M: BaseModel](path: Path, model: type[M]) -> list[M]:
    """Lê um CSV e valida cada linha; reúne todos os erros antes de falhar."""
    rows, errors = [], []
    with path.open(encoding="utf-8", newline="") as f:
        # linha 1 é o cabeçalho, então a primeira linha de dados é a 2
        for line_no, raw in enumerate(csv.DictReader(f), start=2):
            try:
                rows.append(model.model_validate(raw))
            except ValidationError as exc:
                errors.append(f"{path.name}:{line_no}: {exc.errors()[0]['msg']} ({raw})")
    if errors:
        raise IngestionError("\n".join(errors))
    return rows


def to_record(table: str, row: BaseModel) -> dict:
    record = row.model_dump()
    if table == "products":
        record["specs"] = Jsonb(record["specs"])
        if row.product_id in UNRELIABLE_DESCRIPTION_IDS:
            record["description"] = None
    return record


def insert(conn: psycopg.Connection, table: str, records: list[dict]) -> None:
    columns = list(records[0])
    placeholders = ", ".join(f"%({c})s" for c in columns)
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    with conn.cursor() as cur:
        cur.executemany(sql, records)


def load_all(data_dir: Path = DATA_DIR) -> dict[str, int]:
    parsed = {
        table: read_rows(data_dir / f"{CSV_PREFIX}{table}.csv", model) for table, model in TABLES
    }
    counts = {}
    with get_connection(with_vector=False) as conn, conn.transaction():
        conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
        for table, rows in parsed.items():
            insert(conn, table, [to_record(table, r) for r in rows])
            counts[table] = len(rows)
    return counts


def main() -> int:
    try:
        counts = load_all()
    except IngestionError as exc:
        print(f"Erro de validação nos CSVs, nada foi gravado:\n{exc}")
        return 1
    except psycopg.Error as exc:
        print(f"Erro no banco, nada foi gravado: {exc}")
        return 1

    print("Ingestão concluída:")
    for table, n in counts.items():
        print(f"  {table:<12} {n:>4} linhas")
    print(f"  ({len(UNRELIABLE_DESCRIPTION_IDS)} descrições não confiáveis anuladas)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
