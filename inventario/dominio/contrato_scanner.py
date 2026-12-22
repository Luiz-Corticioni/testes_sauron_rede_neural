"""Resultado comum dos perfis de scanner, sem uniformizar sua procedência."""
from datetime import datetime
from typing import NamedTuple


class ResultadoExtracaoScanner(NamedTuple):
    observado_em: datetime
    achados: list[dict[str, str]]
    ignorados: int
    assinatura: str


class PerfilScanner(NamedTuple):
    codigo: str
    nome: str
    detalhe: str


PERFIS_SCANNER = (
    PerfilScanner('trivy', 'Trivy', 'JSON offline; a data é lida do relatório. Comparação entre relatórios disponível para o perfil suportado.'),
    PerfilScanner('osv', 'OSV-Scanner', 'JSON offline; a data é informada por quem importa. Comparação entre relatórios ainda não está disponível.'),
    PerfilScanner('grype', 'Grype', 'JSON offline; a data é informada por quem importa. O perfil considera CVEs diretas e não compara relatórios.'),
)
