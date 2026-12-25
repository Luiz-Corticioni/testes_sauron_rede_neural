"""Perfil offline delimitado de Grype JSON com matches diretos por CVE."""
import hashlib
import json
import re

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from inventario.aplicacao.scanner import LIMITE
from inventario.dominio.observacoes import numero_json_finito, pares_unicos, rejeitar_constante

VERSAO_PURL_GRYPE_ANTERIOR = 'sauron.grype-purl/1'
VERSOES_PURL_GRYPE_ANTERIORES = (VERSAO_PURL_GRYPE_ANTERIOR, 'sauron.grype-purl/2')
VERSAO_PURL_GRYPE = 'sauron.grype-purl/3'


def _documento(conteudo):
    if not isinstance(conteudo, bytes) or len(conteudo) > LIMITE:
        raise ValidationError('Arquivo inválido ou maior que 2 MB.')
    try:
        doc = json.loads(conteudo.decode('utf-8'), object_pairs_hook=pares_unicos,
                         parse_constant=rejeitar_constante, parse_float=numero_json_finito)
        if not isinstance(doc, dict) or not isinstance(doc.get('matches'), list) or len(doc['matches']) > 5000:
            raise ValidationError('Esperado Grype JSON com lista matches de até 5.000 itens.')
        for item in doc['matches']:
            if not isinstance(item, dict) or not isinstance(item.get('artifact'), dict) or not isinstance(item.get('vulnerability'), dict):
                raise ValidationError('Match Grype inválido.')
        return doc
    except (UnicodeDecodeError, ValueError, TypeError, RecursionError) as erro:
        raise ValidationError('Relatório Grype JSON inválido.') from erro


def _chave(item):
    cve = item['vulnerability'].get('id')
    nome, versao = item['artifact'].get('name'), item['artifact'].get('version')
    if (not isinstance(cve, str) or not re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,21}', cve)
            or not all(isinstance(v, str) and 0 < len(v) <= 200 for v in (nome, versao))):
        return None
    return cve, nome, versao


def extrair_grype(conteudo, observado_em):
    try:
        data = parse_datetime(observado_em) if isinstance(observado_em, str) else None
    except ValueError as erro:
        raise ValidationError('Data de observação inválida.') from erro
    if data is None or timezone.is_naive(data):
        raise ValidationError('Informe a data da varredura Grype com fuso.')
    doc = _documento(conteudo)
    achados, ignorados = set(), 0
    for item in doc['matches']:
        chave = _chave(item)
        if chave is None:
            ignorados += 1
        else:
            achados.add(chave)
    dados = [{'cve': c, 'pacote': n, 'versao': v} for c, n, v in sorted(achados)]
    resumo = {'formato': 'Grype', 'data': data.isoformat(), 'achados': dados, 'ignorados': ignorados}
    assinatura = hashlib.sha256(json.dumps(resumo, sort_keys=True).encode()).hexdigest()
    return data, dados, ignorados, assinatura


def extrair_purls_grype(conteudo, achados):
    from inventario.dominio.identificadores_scanner import MAX_PURLS, purl_suportada
    indices = {(a['cve'], a['pacote'], a['versao']): i for i, a in enumerate(achados)}
    resultado = {}
    for item in _documento(conteudo)['matches']:
        chave = _chave(item)
        indice = indices.get(chave)
        if indice is None:
            continue
        registro = resultado.setdefault(str(indice), {'purls': [], 'ausentes': 0, 'nao_suportadas': 0, 'excedidas': False})
        valor = item['artifact'].get('purl')
        if valor is None or valor == '':
            registro['ausentes'] += 1
            continue
        try:
            purl = purl_suportada(valor, chave[2])
        except (ValueError, TypeError):
            registro['nao_suportadas'] += 1
            continue
        if purl not in registro['purls']:
            if len(registro['purls']) >= MAX_PURLS:
                registro['excedidas'] = True
            else:
                registro['purls'].append(purl)
    for registro in resultado.values():
        registro['purls'].sort()
    return {'estado': 'analisado', 'achados': resultado, 'avisos_ghsa': extrair_avisos_grype(conteudo),
            'pares_ghsa_cve': extrair_pares_grype(conteudo)}


def extrair_pares_grype(conteudo):
    """Relaciona somente o ID principal com IDs relacionados do mesmo match."""
    from inventario.dominio.documentos import ADVISORY

    pares = set()
    for item in _documento(conteudo)['matches']:
        relacionados = item.get('relatedVulnerabilities', [])
        if relacionados is None:
            relacionados = []
        if (not isinstance(relacionados, list) or len(relacionados) > 1000
                or not all(isinstance(r, dict) and isinstance(r.get('id'), str) and len(r['id']) <= 200
                           for r in relacionados)):
            raise ValidationError('Vulnerabilidades relacionadas Grype inválidas ou acima do limite.')
        principal = item['vulnerability'].get('id')
        nome, versao = item['artifact'].get('name'), item['artifact'].get('version')
        if (not isinstance(principal, str) or not all(isinstance(v, str) and 0 < len(v) <= 200
                and not any(ord(c) < 32 or ord(c) == 127 for c in v) for v in (nome, versao))):
            continue
        for relacionado in relacionados:
            codigo = relacionado['id']
            if principal.upper().startswith('GHSA-') and ADVISORY.fullmatch(principal) and re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,21}', codigo):
                pares.add((principal.upper(), codigo, nome, versao))
            elif codigo.upper().startswith('GHSA-') and ADVISORY.fullmatch(codigo) and re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,21}', principal):
                pares.add((codigo.upper(), principal, nome, versao))
            if len(pares) > 5000:
                raise ValidationError('Limite de 5.000 pares GHSA–CVE únicos excedido.')
    return [{'ghsa': ghsa, 'cve': cve, 'pacote': nome, 'versao': versao}
            for ghsa, cve, nome, versao in sorted(pares)]


def extrair_avisos_grype(conteudo):
    """Preserva GHSA por arquivo sem inferir equivalência ou criar incidência."""
    from inventario.dominio.documentos import ADVISORY

    avisos = set()
    for item in _documento(conteudo)['matches']:
        codigo = item['vulnerability'].get('id')
        nome, versao = item['artifact'].get('name'), item['artifact'].get('version')
        if (not isinstance(codigo, str) or not codigo.upper().startswith('GHSA-')
                or not ADVISORY.fullmatch(codigo)
                or not all(isinstance(v, str) and 0 < len(v) <= 200 and not any(ord(c) < 32 for c in v)
                           for v in (nome, versao))):
            continue
        avisos.add((codigo.upper(), nome, versao))
    return [{'id': codigo, 'pacote': nome, 'versao': versao} for codigo, nome, versao in sorted(avisos)]
