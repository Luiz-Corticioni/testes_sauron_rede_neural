"""Validação do contrato offline do backtest da fila; não acessa banco ou rede."""
from datetime import datetime, timezone
import math
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def instante(valor, campo):
    if not isinstance(valor, str) or len(valor) > 40:
        raise ValueError(f'{campo}: informe instante ISO com fuso.')
    try:
        resultado = datetime.fromisoformat(valor.replace('Z', '+00:00'))
        if resultado.tzinfo is None or resultado.utcoffset() is None:
            raise ValueError
        return resultado.astimezone(timezone.utc)
    except (ValueError, OverflowError) as erro:
        raise ValueError(f'{campo}: informe instante ISO com fuso.') from erro


def validar(dados, orcamento, seed):
    if not isinstance(dados, dict) or dados.get('formato') != 'alethion.backtest-fila/1':
        raise ValueError('Formato de fotografia não reconhecido.')
    campos = {'formato', 'corte', 'fim', 'fuso_local', 'fonte', 'snapshot_observado_em',
              'snapshot_disponivel_em', 'cobertura_eventos_ate', 'eventos_extraidos_em',
              'politica', 'incidencias', 'eventos'}
    if set(dados) != campos:
        raise ValueError('Campos da fotografia ausentes ou não reconhecidos.')
    if type(orcamento) is not int or not 1 <= orcamento <= 1000 or type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('Orçamento ou semente inválidos.')
    corte = instante(dados.get('corte'), 'corte')
    fim = instante(dados.get('fim'), 'fim')
    cobertura = instante(dados.get('cobertura_eventos_ate'), 'cobertura')
    extracao = instante(dados.get('eventos_extraidos_em'), 'extração')
    if not corte < fim <= cobertura <= extracao:
        raise ValueError('Janela ou cobertura dos eventos inválida.')
    try:
        fuso = ZoneInfo(dados.get('fuso_local'))
    except (TypeError, ValueError, ZoneInfoNotFoundError) as erro:
        raise ValueError('Fuso local inválido.') from erro
    fonte = dados.get('fonte')
    if not isinstance(fonte, str) or not fonte.strip() or len(fonte) > 300:
        raise ValueError('Informe a identificação da fonte histórica.')
    observado = instante(dados.get('snapshot_observado_em'), 'snapshot observado')
    disponivel = instante(dados.get('snapshot_disponivel_em'), 'snapshot disponível')
    if not observado <= disponivel <= corte:
        raise ValueError('Fotografia indisponível no corte.')
    politica = dados.get('politica')
    if not isinstance(politica, dict) or set(politica) != {'versao', 'limiar_cvss', 'limiar_epss'}:
        raise ValueError('Política incompleta.')
    if not isinstance(politica['versao'], str) or not 1 <= len(politica['versao'].strip()) <= 80:
        raise ValueError('Versão da política inválida.')
    for campo, limite in (('limiar_cvss', 10), ('limiar_epss', 1)):
        numero(politica[campo], campo, limite)
    linhas = dados.get('incidencias')
    if not isinstance(linhas, list) or not 1 <= len(linhas) <= 1000:
        raise ValueError('Informe entre 1 e 1000 incidências.')
    ids, pares, ativos, vulnerabilidades = set(), set(), {}, {}
    for item in linhas:
        chaves = {'id', 'ativo', 'cve', 'status', 'detectada_em', 'prazo', 'decisao_pendente', 'exposto', 'kev', 'cvss', 'epss'}
        if not isinstance(item, dict) or not chaves <= set(item):
            raise ValueError('Campos de incidência inválidos ou ausentes.')
        extras = {'aceite_ate', 'aceite_justificativa'} if item['status'] == 'ACEITA' else set()
        if set(item) != chaves | extras:
            raise ValueError('Campos de aceite ausentes ou inesperados.')
        identificador, ativo, cve = item['id'], item['ativo'], item['cve']
        if not isinstance(identificador, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,30}', identificador) or identificador in ids:
            raise ValueError('Identificador de incidência inválido ou duplicado.')
        if not isinstance(ativo, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,30}', ativo):
            raise ValueError('Identificador de ativo inválido.')
        if not isinstance(cve, str) or not re.fullmatch(r'CVE-\d{4}-\d{4,}', cve) or len(cve) > 30:
            raise ValueError('CVE inválida.')
        if (ativo, cve) in pares:
            raise ValueError('Incidência duplicada para ativo e CVE.')
        ids.add(identificador)
        pares.add((ativo, cve))
        if not isinstance(item['status'], str) or item['status'] not in {'ABERTA', 'TRATAMENTO', 'MITIGADA', 'SUGERIDA', 'CORRIGIDA', 'ACEITA'}:
            raise ValueError('Estado não suportado pelo executor.')
        if item['status'] == 'ACEITA':
            data_iso(item['aceite_ate'], 'validade do aceite')
            justificativa = item['aceite_justificativa']
            if not isinstance(justificativa, str) or not justificativa.strip() or len(justificativa) > 500:
                raise ValueError('Aceite exige justificativa declarada de até 500 caracteres.')
        if not isinstance(item['decisao_pendente'], str) or item['decisao_pendente'] not in {'', 'ACEITA', 'CORRIGIDA', 'MITIGADA'}:
            raise ValueError('Decisão pendente inválida.')
        if type(item['exposto']) is not bool or type(item['kev']) is not bool:
            raise ValueError('Exposição e KEV devem ser booleanos declarados.')
        numero(item['cvss'], 'CVSS', 10)
        if abs(item['cvss'] * 10 - round(item['cvss'] * 10)) > 1e-8:
            raise ValueError('CVSS exige uma casa decimal no máximo.')
        for campo in ('detectada_em', 'prazo'):
            if item[campo] is not None:
                data_iso(item[campo], campo)
        if item['detectada_em'] is None or data_iso(item['detectada_em'], 'detecção') > corte.astimezone(fuso).date():
            raise ValueError('Detecção ausente ou posterior ao corte.')
        epss = item['epss']
        if epss is not None:
            if not isinstance(epss, dict) or set(epss) != {'valor', 'data', 'observado_em', 'disponivel_em', 'observacao_coerente'}:
                raise ValueError('Observação EPSS incompleta.')
            numero(epss['valor'], 'EPSS', 1)
            dia = data_iso(epss['data'], 'data EPSS')
            if type(epss['observacao_coerente']) is not bool or dia > corte.date():
                raise ValueError('EPSS futuro ou coerência inválida.')
            observado_epss = instante(epss['observado_em'], 'EPSS observado')
            if dia > observado_epss.date() or not observado_epss <= instante(epss['disponivel_em'], 'EPSS disponível') <= corte:
                raise ValueError('EPSS indisponível no corte.')
        if ativo in ativos and ativos[ativo] != item['exposto']:
            raise ValueError('Exposição conflitante para o mesmo ativo.')
        ativos[ativo] = item['exposto']
        contexto = (item['kev'], item['cvss'], epss)
        if cve in vulnerabilidades and vulnerabilidades[cve] != contexto:
            raise ValueError('Dados conflitantes para a mesma CVE.')
        vulnerabilidades[cve] = contexto
    eventos = dados.get('eventos')
    if not isinstance(eventos, list) or len(eventos) > 10000:
        raise ValueError('Lista de eventos inválida.')
    atingidas = set()
    for evento in eventos:
        if not isinstance(evento, dict) or set(evento) != {'incidencia', 'ocorrido_em', 'disponivel_em'} or evento['incidencia'] not in ids:
            raise ValueError('Evento sem incidência identificável.')
        ocorrido, visto = instante(evento['ocorrido_em'], 'evento'), instante(evento['disponivel_em'], 'evento disponível')
        if not corte < ocorrido <= fim or not ocorrido <= visto <= extracao:
            raise ValueError('Data de evento fora da janela ou extração.')
        atingidas.add(evento['incidencia'])
    return corte, fuso, atingidas


def numero(valor, campo, maximo):
    if type(valor) not in (int, float) or not math.isfinite(valor) or not 0 <= valor <= maximo:
        raise ValueError(f'{campo}: número inválido.')


def data_iso(valor, campo):
    from datetime import date
    if not isinstance(valor, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', valor):
        raise ValueError(f'{campo}: data inválida.')
    try:
        return date.fromisoformat(valor)
    except ValueError as erro:
        raise ValueError(f'{campo}: data inválida.') from erro
