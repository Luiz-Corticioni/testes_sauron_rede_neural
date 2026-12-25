"""Perfil restrito de saída JSON do OSV-Scanner; importação offline."""
import hashlib
import json
import re
from django.core.exceptions import ValidationError
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from inventario.aplicacao.scanner import LIMITE
from inventario.dominio.observacoes import numero_json_finito, pares_unicos, rejeitar_constante

VERSAO_PURL_OSV_ANTERIOR = 'sauron.osv-purl/1'
VERSOES_PURL_OSV_ANTERIORES = (VERSAO_PURL_OSV_ANTERIOR, 'sauron.osv-purl/2', 'sauron.osv-purl/3', 'sauron.osv-purl/4')
VERSAO_PURL_OSV = 'sauron.osv-purl/5'


def identidade_purl_osv_coerente(ecossistema, nome, obj):
    if ecossistema == 'PyPI':
        return (bool(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?', nome))
                and obj.type == 'pypi' and not obj.namespace
                and re.sub(r'[-_.]+', '-', obj.name).lower() == re.sub(r'[-_.]+', '-', nome).lower())
    if ecossistema == 'npm':
        parte = r'[a-z0-9][a-z0-9._~-]*'
        if re.fullmatch(parte, nome):
            return obj.type == 'npm' and not obj.namespace and obj.name == nome
        if re.fullmatch(r'@' + parte + '/' + parte, nome):
            escopo, pacote = nome.split('/', 1)
            return obj.type == 'npm' and obj.namespace == escopo and obj.name == pacote
    if ecossistema == 'Maven' and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*:[A-Za-z0-9][A-Za-z0-9_.-]*', nome):
        grupo, artefato = nome.split(':', 1)
        return obj.type == 'maven' and obj.namespace == grupo and obj.name == artefato
    if ecossistema == 'Go' and re.fullmatch(r'[a-z0-9][a-z0-9.-]*/[a-z0-9._~/-]+', nome):
        return obj.type == 'golang' and bool(obj.namespace) and f'{obj.namespace}/{obj.name}' == nome
    if ecossistema == 'crates.io' and re.fullmatch(r'[a-z0-9][a-z0-9_-]*', nome):
        return obj.type == 'cargo' and not obj.namespace and obj.name == nome
    if ecossistema in ('NuGet', 'RubyGems') and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', nome):
        tipo = 'nuget' if ecossistema == 'NuGet' else 'gem'
        return obj.type == tipo and not obj.namespace and obj.name == nome
    return False


def rotulo_pacote(ecossistema, nome):
    # Escape do separador torna pares distintos de ecossistema/nome inequívocos.
    def escapar(texto):
        return texto.replace('%', '%25').replace(':', '%3A')
    return f'{escapar(ecossistema)}:{escapar(nome)}'


def extrair_osv(conteudo, observado_em):
    if not isinstance(conteudo, bytes) or len(conteudo) > LIMITE:
        raise ValidationError('Arquivo inválido ou maior que 2 MB.')
    try:
        data = parse_datetime(observado_em) if isinstance(observado_em, str) else None
    except ValueError as erro:
        raise ValidationError('Data de observação inválida.') from erro
    if data is None or timezone.is_naive(data):
        raise ValidationError('Informe a data da varredura com fuso, por exemplo 2026-11-18T10:30:00-03:00.')
    try:
        documento = json.loads(conteudo.decode('utf-8'), object_pairs_hook=pares_unicos,
                               parse_constant=rejeitar_constante, parse_float=numero_json_finito)
        if not isinstance(documento, dict) or not isinstance(documento.get('results'), list):
            raise ValidationError('Esperado JSON do OSV-Scanner com results como lista.')
        if len(documento['results']) > 500:
            raise ValidationError('Muitos grupos de resultados.')
        achados, ignorados, total = set(), 0, 0
        for grupo in documento['results']:
            if not isinstance(grupo, dict) or not isinstance(grupo.get('packages'), list):
                raise ValidationError('Grupo de pacotes inválido.')
            for registro in grupo['packages']:
                if not isinstance(registro, dict) or not isinstance(registro.get('package'), dict) or not isinstance(registro.get('vulnerabilities', []), list):
                    raise ValidationError('Registro de pacote inválido.')
                pacote = registro['package']
                nome, versao, ecossistema = pacote.get('name'), pacote.get('version'), pacote.get('ecosystem')
                for vulnerabilidade in registro.get('vulnerabilities', []):
                    total += 1
                    if total > 5000 or not isinstance(vulnerabilidade, dict):
                        raise ValidationError('Limite de 5.000 achados excedido ou achado inválido.')
                    aliases = vulnerabilidade.get('aliases', [])
                    if not isinstance(aliases, list) or len(aliases) > 1000 or not all(isinstance(a, str) and len(a) <= 200 for a in aliases):
                        raise ValidationError('Lista de aliases inválida.')
                    identidade = vulnerabilidade.get('id')
                    if not isinstance(identidade, str) or not identidade or len(identidade) > 200:
                        raise ValidationError('Identificador de vulnerabilidade inválido.')
                    ids = [a for a in [identidade, *aliases] if isinstance(a, str) and re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,21}', a)]
                    if not ids or not all(isinstance(v, str) and 0 < len(v) <= 200 for v in (nome, versao, ecossistema)):
                        ignorados += 1
                        continue
                    pacote_rotulo = rotulo_pacote(ecossistema, nome)
                    if len(pacote_rotulo) > 200:
                        ignorados += 1
                        continue
                    for cve in ids:
                        achados.add((cve, pacote_rotulo, versao))
                        if len(achados) > 5000:
                            raise ValidationError('Limite de 5.000 achados únicos excedido.')
        dados = [{'cve': c, 'pacote': n, 'versao': v} for c, n, v in sorted(achados)]
        resumo = {'formato': 'OSV', 'data': data.isoformat(), 'achados': dados, 'ignorados': ignorados}
        assinatura = hashlib.sha256(json.dumps(resumo, sort_keys=True).encode()).hexdigest()
        return data, dados, ignorados, assinatura
    except (UnicodeDecodeError, ValueError, TypeError, RecursionError) as erro:
        raise ValidationError('Relatório JSON inválido.') from erro


def extrair_purls_osv(conteudo, achados):
    """Chamar após extrair_osv; preserva PURLs explícitas no perfil suportado."""
    from packageurl import PackageURL
    from inventario.dominio.identificadores_scanner import MAX_PURLS, purl_suportada

    doc = json.loads(conteudo.decode('utf-8'), object_pairs_hook=pares_unicos,
                     parse_constant=rejeitar_constante, parse_float=numero_json_finito)
    indices = {(a['cve'], a['pacote'], a['versao']): i for i, a in enumerate(achados)}
    resultado = {}
    for grupo in doc['results']:
        for entrada in grupo['packages']:
            pacote = entrada['package']
            nome, versao, ecossistema = pacote.get('name'), pacote.get('version'), pacote.get('ecosystem')
            if not all(isinstance(v, str) and 0 < len(v) <= 200 for v in (nome, versao, ecossistema)):
                continue
            rotulo = rotulo_pacote(ecossistema, nome)
            for vulnerabilidade in entrada.get('vulnerabilities', []):
                ids = {v for v in [vulnerabilidade['id'], *vulnerabilidade.get('aliases', [])]
                       if re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,21}', v)}
                for cve in ids:
                    indice = indices.get((cve, rotulo, versao))
                    if indice is None:
                        continue
                    registro = resultado.setdefault(str(indice), {'purls': [], 'ausentes': 0, 'nao_suportadas': 0, 'excedidas': False})
                    valor = pacote.get('purl')
                    if valor is None or valor == '':
                        registro['ausentes'] += 1
                        continue
                    try:
                        purl = purl_suportada(valor, versao)
                        obj = PackageURL.from_string(purl)
                        if not identidade_purl_osv_coerente(ecossistema, nome, obj):
                            raise ValueError('PURL e pacote fora do perfil ou divergentes.')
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
    return {'estado': 'analisado', 'achados': resultado, 'avisos_ghsa': extrair_avisos_osv(conteudo),
            'pares_ghsa_cve': extrair_pares_ghsa_cve_osv(conteudo)}


def extrair_pares_ghsa_cve_osv(conteudo):
    """Pares declarados no mesmo registro OSV, sem inferir identidade entre registros."""
    from inventario.dominio.documentos import ADVISORY

    doc = json.loads(conteudo.decode('utf-8'), object_pairs_hook=pares_unicos,
                     parse_constant=rejeitar_constante, parse_float=numero_json_finito)
    pares = set()
    for grupo in doc['results']:
        for registro in grupo['packages']:
            pacote = registro['package']
            nome, versao, ecossistema = pacote.get('name'), pacote.get('version'), pacote.get('ecosystem')
            if not all(isinstance(v, str) and 0 < len(v) <= 200 and not any(ord(c) < 32 for c in v)
                       for v in (nome, versao, ecossistema)):
                continue
            rotulo = rotulo_pacote(ecossistema, nome)
            if len(rotulo) > 200:
                continue
            for vulnerabilidade in registro.get('vulnerabilities', []):
                ids = [vulnerabilidade['id'], *vulnerabilidade.get('aliases', [])]
                ghsas = {v.upper() for v in ids if v.upper().startswith('GHSA-') and ADVISORY.fullmatch(v)}
                cves = {v for v in ids if re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,21}', v)}
                for ghsa in ghsas:
                    for cve in cves:
                        pares.add((ghsa, cve, rotulo, versao))
                        if len(pares) > 5000:
                            raise ValidationError('Limite de 5.000 pares GHSA–CVE únicos excedido.')
    return [{'ghsa': ghsa, 'cve': cve, 'pacote': nome, 'versao': versao}
            for ghsa, cve, nome, versao in sorted(pares)]


def extrair_avisos_osv(conteudo):
    """Identificadores declarados em ID ou aliases, sem inferência adicional."""
    from inventario.dominio.documentos import ADVISORY

    doc = json.loads(conteudo.decode('utf-8'), object_pairs_hook=pares_unicos,
                     parse_constant=rejeitar_constante, parse_float=numero_json_finito)
    avisos = {}
    for grupo in doc['results']:
        for registro in grupo['packages']:
            pacote = registro['package']
            nome, versao, ecossistema = pacote.get('name'), pacote.get('version'), pacote.get('ecosystem')
            if not all(isinstance(v, str) and 0 < len(v) <= 200 and not any(ord(c) < 32 for c in v)
                       for v in (nome, versao, ecossistema)):
                continue
            rotulo = rotulo_pacote(ecossistema, nome)
            if len(rotulo) > 200:
                continue
            for vulnerabilidade in registro.get('vulnerabilities', []):
                identificadores = [('id', vulnerabilidade['id'])] + [('alias', a) for a in vulnerabilidade.get('aliases', [])]
                for origem, codigo in identificadores:
                    if codigo.upper().startswith('GHSA-') and ADVISORY.fullmatch(codigo):
                        avisos.setdefault((codigo.upper(), rotulo, versao), set()).add(origem)
                        if len(avisos) > 5000:
                            raise ValidationError('Limite de 5.000 avisos GHSA únicos excedido.')
    return [{'id': codigo, 'pacote': nome, 'versao': versao, 'origens': sorted(avisos[(codigo, nome, versao)])}
            for codigo, nome, versao in sorted(avisos)]
