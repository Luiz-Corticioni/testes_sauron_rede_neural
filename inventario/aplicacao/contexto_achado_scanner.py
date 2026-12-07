"""Candidatos por ativo e CVE e comparação textual consultiva de componente."""
from inventario.aplicacao.autorizacao import exigir
from inventario.aplicacao.documentos import LEITURA
from inventario.models import Incidencia


def associar_candidatos(usuario, relatorio, achados):
    exigir(usuario, *LEITURA)
    cves = {item['cve'] for item in achados}
    if not cves:
        return
    registros = Incidencia.objects.filter(ativo_id=relatorio.ativo_id, vulnerabilidade__cve_id__in=cves).values(
        'id', 'status', 'vulnerabilidade__cve_id', 'software__ativo_id', 'software__nome', 'software__versao',
        'software__purl', 'software__cpe23')
    rotulos = dict(Incidencia.STATUS)
    candidatos = {item['vulnerabilidade__cve_id']: {**item, 'rotulo_status': rotulos.get(item['status'], 'Desconhecido')}
                  for item in registros}
    for item in achados:
        item['incidencia_candidata'] = candidatos.get(item['cve'])
        candidato = item['incidencia_candidata']
        if not candidato:
            continue
        if candidato['software__ativo_id'] != relatorio.ativo_id:
            item['comparacao_componente'] = 'Sem software vinculado ao mesmo ativo'
        else:
            item['identificadores_software'] = {'purl': candidato['software__purl'], 'cpe': candidato['software__cpe23']}
            if candidato['software__nome'] == item['pacote'] and candidato['software__versao'] == item['versao']:
                item['comparacao_componente'] = 'Nome e versão coincidem textualmente'
            else:
                item['comparacao_componente'] = 'Nome ou versão diferem do software vinculado'
