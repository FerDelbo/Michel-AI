"""Estrutura comum do pipeline de qualidade: o registro de um problema encontrado."""

from dataclasses import dataclass, field
from enum import StrEnum


class Severity(StrEnum):
    ALTA = "alta"  # afetaria a resposta ao cliente se não tratado
    MEDIA = "média"  # inconsistência relevante, sem correção segura
    BAIXA = "baixa"  # cosmético ou informativo


class Treatment(StrEnum):
    ANULADO = "anulado"  # valor removido na carga (dado bruto intacto)
    CORRIGIDO = "corrigido"  # valor transformado por regra determinística
    REGISTRADO = "registrado"  # mantido como está; documentado e tratado pelo agente


@dataclass(frozen=True)
class Issue:
    rule: str
    severity: Severity
    treatment: Treatment
    table: str
    record_ids: tuple[int, ...]
    detail: str
    examples: tuple[str, ...] = field(default_factory=tuple)
