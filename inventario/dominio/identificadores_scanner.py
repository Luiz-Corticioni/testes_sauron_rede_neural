"""Extrai um perfil limitado de PURL por arquivo Trivy, sem inferir aplicabilidade."""
import hashlib
import json
import re
from urllib.parse import parse_qsl
from django.core.exceptions import ValidationError
from packageurl import PackageURL

from inventario.dominio.documentos import purl_exata
from inventario.dominio.observacoes import numero_json_finito, pares_unicos, rejeitar_constante

VERSAO = 'sauron.trivy-purl/1'
MAX_PURLS = 8
QUALIFICADORES = {'arch', 'distro', 'epoch'}


def purl_suportada(valor, versao):
    if not isinstance(valor, str) or not valor or len(valor) > 512:
        raise ValueError('PURL ausente ou inválida.')
    if '?' in valor:
        consulta = valor.split('?', 1)[1].split('#', 1)[0]
        pares = parse_qsl(consulta, keep_blank_values=True, strict_parsing=True, max_num_fields=16, errors='strict')
        chaves = [chave.lower() for chave, _ in pares]
        if len(chaves) != len(set(chaves)):
            raise ValueError('Qualificador repetido.')
    normalizada = purl_exata(valor, versao)
    objeto = PackageURL.from_string(normalizada)
    if any(any(ord(c) < 32 or ord(c) == 127 for c in campo) for campo in
           (objeto.type, objeto.namespace or '', objeto.name, objeto.version or '')):
        raise ValueError('Caracteres de controle fora do perfil.')
    if objeto.subpath:
        raise ValueError('Subcaminho fora do perfil.')
    for chave, item in (objeto.qualifiers or {}).items():
        if chave not in QUALIFICADORES or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+~-]{0,127}', item):
            raise ValueError('Qualificador fora do perfil.')
    return normalizada


def extrair_trivy(conteudo, achados):
    """O chamador já validou o relatório; chaves repetidas desativam metadados."""
    try:
        doc = json.loads(conteudo.decode('utf-8'), object_pairs_hook=pares_unicos,
                         parse_constant=rejeitar_constante, parse_float=numero_json_finito)
    except (ValueError, TypeError, UnicodeDecodeError, RecursionError):
        return {'estado': 'incompativel', 'achados': {}}
    indices = {(item['cve'], item['pacote'], item['versao']): indice for indice, item in enumerate(achados)}
    resultado = {}
    for grupo in doc.get('Results', []):
        for item in grupo.get('Vulnerabilities', []):
            chave = (item.get('VulnerabilityID'), item.get('PkgName'), item.get('InstalledVersion'))
            if not all(isinstance(valor, str) for valor in chave):
                continue
            indice = indices.get(chave)
            if indice is None:
                continue
            registro = resultado.setdefault(str(indice), {'purls': [], 'ausentes': 0, 'nao_suportadas': 0, 'excedidas': False})
            identificador = item.get('PkgIdentifier')
            if identificador is not None and not isinstance(identificador, dict):
                registro['nao_suportadas'] += 1
                continue
            valor = identificador.get('PURL') if isinstance(identificador, dict) else None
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
    return {'estado': 'analisado', 'achados': resultado,
            'versao_avisos': 'sauron.trivy-ghsa/1', 'avisos_ghsa': extrair_avisos_trivy(conteudo),
            'versao_pares': 'sauron.trivy-alias/1', 'pares_ghsa_cve': extrair_pares_trivy(conteudo)}


def extrair_pares_trivy(conteudo):
    """Relaciona o ID principal a VendorIDs do mesmo achado e alvo declarado."""
    from inventario.dominio.documentos import ADVISORY

    doc = json.loads(conteudo.decode('utf-8'), object_pairs_hook=pares_unicos,
                     parse_constant=rejeitar_constante, parse_float=numero_json_finito)
    pares = set()
    for grupo in doc.get('Results', []):
        alvo = grupo.get('Target')
        alvo_sha = hashlib.sha256(alvo.encode()).hexdigest() if isinstance(alvo, str) and alvo.strip() and len(alvo) <= 4000 else ''
        for item in grupo.get('Vulnerabilities', []):
            ids = item.get('VendorIDs', [])
            if ids is None:
                ids = []
            if not isinstance(ids, list) or len(ids) > 1000 or not all(isinstance(x, str) and len(x) <= 200 for x in ids):
                raise ValidationError('VendorIDs inválidos ou acima do limite.')
            principal, nome, versao = item.get('VulnerabilityID'), item.get('PkgName'), item.get('InstalledVersion')
            if (not isinstance(principal, str) or not all(isinstance(v, str) and 0 < len(v) <= 200
                    and not any(ord(c) < 32 or ord(c) == 127 for c in v) for v in (nome, versao))):
                continue
            for codigo in ids:
                if principal.upper().startswith('GHSA-') and ADVISORY.fullmatch(principal) and re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,21}', codigo):
                    pares.add((principal.upper(), codigo, nome, versao, alvo_sha))
                elif codigo.upper().startswith('GHSA-') and ADVISORY.fullmatch(codigo) and re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,21}', principal):
                    pares.add((codigo.upper(), principal, nome, versao, alvo_sha))
                if len(pares) > 5000:
                    raise ValidationError('Limite de 5.000 pares GHSA–CVE únicos excedido.')
    return [{'ghsa': ghsa, 'cve': cve, 'pacote': nome, 'versao': versao, 'alvo_sha256': alvo}
            for ghsa, cve, nome, versao, alvo in sorted(pares)]


def extrair_avisos_trivy(conteudo):
    """O chamador valida o relatório; GHSA não vira CVE ou incidência."""
    from inventario.dominio.documentos import ADVISORY

    doc = json.loads(conteudo.decode('utf-8'), object_pairs_hook=pares_unicos,
                     parse_constant=rejeitar_constante, parse_float=numero_json_finito)
    avisos = set()
    for grupo in doc.get('Results', []):
        alvo = grupo.get('Target')
        alvo_sha = hashlib.sha256(alvo.encode()).hexdigest() if isinstance(alvo, str) and alvo.strip() and len(alvo) <= 4000 else ''
        for item in grupo.get('Vulnerabilities', []):
            codigo, nome, versao = item.get('VulnerabilityID'), item.get('PkgName'), item.get('InstalledVersion')
            if (not isinstance(codigo, str) or not codigo.upper().startswith('GHSA-') or not ADVISORY.fullmatch(codigo)
                    or not all(isinstance(v, str) and 0 < len(v) <= 200 and not any(ord(c) < 32 for c in v)
                               for v in (nome, versao))):
                continue
            avisos.add((codigo.upper(), nome, versao, alvo_sha))
    return [{'id': codigo, 'pacote': nome, 'versao': versao, 'alvo_sha256': alvo}
            for codigo, nome, versao, alvo in sorted(avisos)]


def comparar(registro, purl_cadastrada, versao_cadastrada=None):
    if not isinstance(registro, dict) or set(registro) != {'purls', 'ausentes', 'nao_suportadas', 'excedidas'}:
        return 'indisponivel'
    purls = registro['purls']
    if (not isinstance(purls, list) or len(purls) > MAX_PURLS
            or not all(isinstance(p, str) and len(p) <= 512 for p in purls)
            or type(registro['ausentes']) is not int or registro['ausentes'] < 0
            or type(registro['nao_suportadas']) is not int or registro['nao_suportadas'] < 0
            or type(registro['excedidas']) is not bool):
        return 'indisponivel'
    if not purls:
        return 'indisponivel'
    try:
        if len(set(purls)) != len(purls):
            return 'indisponivel'
        for purl in purls:
            versao = PackageURL.from_string(purl).version
            if not versao or purl_suportada(purl, versao) != purl:
                return 'indisponivel'
    except (ValueError, TypeError, RecursionError):
        return 'indisponivel'
    if len(purls) != 1 or registro['ausentes'] or registro['nao_suportadas'] or registro['excedidas']:
        return 'ambiguo'
    if purl_cadastrada is None or purl_cadastrada == '':
        return 'sem_cadastro'
    try:
        if purl_exata(purl_cadastrada, versao_cadastrada) != purl_cadastrada:
            return 'indisponivel'
    except (ValueError, TypeError, RecursionError):
        return 'indisponivel'
    return 'igual' if purls[0] == purl_cadastrada else 'diferente'
