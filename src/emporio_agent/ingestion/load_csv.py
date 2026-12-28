"""Pipeline de ingestão: CSVs de data/ → PostgreSQL.

    1. validar   Pydantic: tipo e formato        → erro grave REJEITA tudo
    2. limpar    defeitos com correção segura    → ANULA ou CORRIGE (cleaning.py)
    3. checar    inconsistências sem correção    → REGISTRA (checks.py)
    4. carregar  schema recriado + inserts       → numa única transação

Ao final gera docs/data_quality_report.md. Os CSVs (camada bruta) nunca são alterados.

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
from emporio_agent.ingestion.checks import run_checks
from emporio_agent.ingestion.cleaning import CleaningError, clean_products
from emporio_agent.ingestion.models import (
    Category,
    Customer,
    Order,
    OrderItem,
    Product,
    Promotion,
)
from emporio_agent.ingestion.quality import Issue
from emporio_agent.ingestion.report import write_report

SCHEMA_FILE = PROJECT_ROOT / "db" / "schema.sql"
REPORT_FILE = PROJECT_ROOT / "docs" / "data_quality_report.md"
CSV_PREFIX = "desafio_tecnico_ai_eng - "

# ordem respeita as foreign keys
TABLES: list[tuple[str, type[BaseModel]]] = [
    ("categories", Category),
    ("products", Product),
    ("customers", Customer),
    ("promotions", Promotion),
    ("orders", Order),
    ("order_items", OrderItem),
]

Data = dict[str, list[dict]]


class IngestionError(Exception):
    pass


# --- 1. validar -------------------------------------------------------------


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


def extract(data_dir: Path) -> Data:
    return {
        table: [row.model_dump() for row in read_rows(data_dir / f"{CSV_PREFIX}{table}.csv", model)]
        for table, model in TABLES
    }


# --- 2. limpar + 3. checar ----------------------------------------------------


def transform(data: Data) -> tuple[Data, list[Issue]]:
    try:
        products, issues = clean_products(data["products"])
    except CleaningError as exc:
        raise IngestionError(f"products.csv: {exc}") from exc
    cleaned = {**data, "products": products}
    return cleaned, issues + run_checks(cleaned)


# --- 4. carregar ---------------------------------------------------------------


def insert(conn: psycopg.Connection, table: str, records: list[dict]) -> None:
    columns = list(records[0])
    placeholders = ", ".join(f"%({c})s" for c in columns)
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    with conn.cursor() as cur:
        cur.executemany(sql, records)


def load(data: Data) -> dict[str, int]:
    counts = {}
    with get_connection(with_vector=False) as conn, conn.transaction():
        conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
        for table, _ in TABLES:
            records = data[table]
            if table == "products":
                records = [{**r, "specs": Jsonb(r["specs"])} for r in records]
            insert(conn, table, records)
            counts[table] = len(records)
    return counts


def run_pipeline(data_dir: Path = DATA_DIR, report_file: Path = REPORT_FILE) -> list[Issue]:
    data, issues = transform(extract(data_dir))
    counts = load(data)
    write_report(report_file, issues, counts)
    return issues


def main() -> int:
    try:
        issues = run_pipeline()
    except IngestionError as exc:
        print(f"Erro de validação nos CSVs, nada foi gravado:\n{exc}")
        return 1
    except psycopg.Error as exc:
        print(f"Erro no banco, nada foi gravado: {exc}")
        return 1

    print("Ingestão concluída. Problemas de qualidade:")
    for issue in issues:
        print(
            f"  [{issue.severity:<5}] {issue.treatment:<10} {issue.rule} ({len(issue.record_ids)})"
        )
    print(f"Relatório: {REPORT_FILE.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
