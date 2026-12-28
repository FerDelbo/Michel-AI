"""Gera docs/data_quality_report.md a partir dos Issues do pipeline.

O relatório é saída do código, não texto escrito à mão: é refeito a cada ingestão e é
determinístico (sem data/hora), então o diff no Git mostra só mudanças reais nos dados.
"""

from pathlib import Path

from emporio_agent.ingestion.quality import Issue, Severity

SEVERITY_ORDER = {Severity.ALTA: 0, Severity.MEDIA: 1, Severity.BAIXA: 2}


def _ids(issue: Issue, limit: int = 12) -> str:
    ids = [str(i) for i in issue.record_ids]
    shown = ", ".join(ids[:limit])
    return f"{shown} (+{len(ids) - limit})" if len(ids) > limit else shown


def render_report(issues: list[Issue], counts: dict[str, int]) -> str:
    issues = sorted(issues, key=lambda i: (SEVERITY_ORDER[i.severity], i.rule))
    lines = [
        "# Relatório de qualidade dos dados",
        "",
        "> Gerado automaticamente por `python -m emporio_agent.ingestion.load_csv`. "
        "Não edite à mão.",
        "> Decisões e suposições estão em [DATA_NOTES.md](DATA_NOTES.md).",
        "",
        "## Linhas carregadas",
        "",
        "| Tabela | Linhas |",
        "|---|---|",
        *(f"| {table} | {n} |" for table, n in counts.items()),
        "",
        "## Problemas encontrados",
        "",
        "Tratamentos: **anulado** (valor removido na carga), **corrigido** (regra determinística), "
        "**registrado** (mantido; sem correção segura).",
        "",
        "| Regra | Severidade | Tratamento | Tabela | Registros |",
        "|---|---|---|---|---|",
        *(f"| `{i.rule}` | {i.severity} | {i.treatment} | {i.table} | {_ids(i)} |" for i in issues),
        "",
        "## Detalhes",
        "",
    ]
    for issue in issues:
        lines += [f"### `{issue.rule}`", "", issue.detail, ""]
        lines += [f"- {example}" for example in issue.examples]
        if issue.examples:
            lines.append("")
    return "\n".join(lines)


def write_report(path: Path, issues: list[Issue], counts: dict[str, int]) -> None:
    path.write_text(render_report(issues, counts), encoding="utf-8")
