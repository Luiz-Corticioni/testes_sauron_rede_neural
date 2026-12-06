"""Histórico consultivo de achados, sem inferir correção ou criar vínculos."""
from inventario.models import RelatorioScanner, RevisaoAchadoScanner

LIMITE_RELATORIOS = 50
LIMITE_REVISOES = 500


def historico_achado(referencia, indice, ver_revisoes=False):
    achado = referencia.achados[indice]
    chave = (achado['cve'], achado['pacote'], achado['versao'])
    grupos_referencia = referencia.grupos_comparacao or []
    alvos = {grupo['alvo_sha256'] for grupo in grupos_referencia if list(chave) in grupo['achados']}
    consulta = RelatorioScanner.objects.filter(ativo_id=referencia.ativo_id, escopo=referencia.escopo,
        origem=referencia.origem, formato=referencia.formato).select_related('importado_por').order_by('-observado_em', '-pk')
    registros = list(consulta[:LIMITE_RELATORIOS + 1])
    limitado = len(registros) > LIMITE_RELATORIOS
    registros = registros[:LIMITE_RELATORIOS]
    if referencia.pk not in {r.pk for r in registros}:
        registros[-1:] = [referencia]
        limitado = True
    indices = {}
    linhas = []
    for relatorio in registros:
        indice_local = next((i for i, item in enumerate(relatorio.achados)
            if (item['cve'], item['pacote'], item['versao']) == chave), None)
        if indice_local is not None:
            indices[relatorio.pk] = indice_local
        grupos = relatorio.grupos_comparacao or []
        hashes_ref = [g['alvo_sha256'] for g in grupos_referencia]
        hashes_atual = [g['alvo_sha256'] for g in grupos]
        comparavel = (referencia.formato == 'trivy' and bool(alvos) and bool(grupos)
            and len(set(hashes_ref)) == len(hashes_ref) and len(set(hashes_atual)) == len(hashes_atual)
            and set(hashes_ref) == set(hashes_atual)
            and bool(referencia.alvo_sha256) and referencia.alvo_sha256 == relatorio.alvo_sha256)
        if comparavel:
            por_alvo = {g['alvo_sha256']: g['achados'] for g in grupos}
            presentes = sorted(a for a in alvos if list(chave) in por_alvo.get(a, []))
            ausentes = sorted(alvos - set(presentes))
            estado = 'Presente em todos os alvos de referência' if not ausentes else (
                'Presente em parte dos alvos de referência' if presentes else 'Não encontrado entre achados reconhecidos dos alvos de referência')
        else:
            presentes, ausentes = [], []
            estado = 'Encontrado; associação ao alvo não comparável' if indice_local is not None else 'Comparação de alvo indisponível'
        linhas.append({'relatorio': relatorio, 'indice': indice_local, 'estado': estado,
                       'presentes': presentes, 'ausentes': ausentes, 'revisoes': []})
    revisoes_limitadas = False
    if ver_revisoes and indices:
        revisoes = list(RevisaoAchadoScanner.objects.filter(relatorio_id__in=indices)
            .select_related('autor').order_by('-criado_em', '-pk')[:LIMITE_REVISOES + 1])
        revisoes_limitadas = len(revisoes) > LIMITE_REVISOES
        por_relatorio = {linha['relatorio'].pk: linha for linha in linhas}
        for revisao in revisoes[:LIMITE_REVISOES]:
            if indices.get(revisao.relatorio_id) == revisao.indice:
                por_relatorio[revisao.relatorio_id]['revisoes'].append(revisao)
    return {'achado': achado, 'linhas': linhas, 'limitado': limitado,
            'revisoes_limitadas': revisoes_limitadas, 'ver_revisoes': ver_revisoes,
            'alvos_referencia': sorted(alvos)}
