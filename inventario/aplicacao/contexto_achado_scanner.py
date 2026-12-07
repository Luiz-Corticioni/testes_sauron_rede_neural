"""Candidatos por ativo e CVE; não confirma componente, versão ou afetação."""
from inventario.aplicacao.autorizacao import exigir
from inventario.aplicacao.documentos import LEITURA
from inventario.models import Incidencia


def associar_candidatos(usuario, relatorio, achados):
    exigir(usuario, *LEITURA)
    cves = {item['cve'] for item in achados}
    if not cves:
        return
    registros = Incidencia.objects.filter(ativo_id=relatorio.ativo_id, vulnerabilidade__cve_id__in=cves).values(
        'id', 'status', 'vulnerabilidade__cve_id')
    rotulos = dict(Incidencia.STATUS)
    candidatos = {item['vulnerabilidade__cve_id']: {**item, 'rotulo_status': rotulos.get(item['status'], 'Desconhecido')}
                  for item in registros}
    for item in achados:
        item['incidencia_candidata'] = candidatos.get(item['cve'])
