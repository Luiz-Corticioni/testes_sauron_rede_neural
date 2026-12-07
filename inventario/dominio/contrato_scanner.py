"""Resultado comum dos perfis de scanner, sem uniformizar sua procedência."""
from datetime import datetime
from typing import NamedTuple


class ResultadoExtracaoScanner(NamedTuple):
    observado_em: datetime
    achados: list[dict[str, str]]
    ignorados: int
    assinatura: str
