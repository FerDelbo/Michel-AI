"""Verifica se o banco está acessível e com as extensões necessárias.

Uso:  uv run python -m emporio_agent.db.check
"""

import sys

from emporio_agent.db.connection import get_connection

REQUIRED_EXTENSIONS = {"vector", "unaccent"}


def main() -> int:
    try:
        # sem register_vector: se a extensão faltar, queremos a mensagem abaixo, não um erro
        with get_connection(with_vector=False) as conn:
            version = conn.execute("SHOW server_version").fetchone()[0]
            rows = conn.execute("SELECT extname, extversion FROM pg_extension").fetchall()
    except Exception as exc:
        print(f"Falha ao conectar no banco: {exc}")
        print("O container está rodando?  docker compose up -d")
        return 1

    installed = dict(rows)
    print(f"PostgreSQL {version} OK")
    for ext in sorted(REQUIRED_EXTENSIONS):
        status = f"v{installed[ext]}" if ext in installed else "AUSENTE"
        print(f"  extensão {ext}: {status}")

    missing = REQUIRED_EXTENSIONS - installed.keys()
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
