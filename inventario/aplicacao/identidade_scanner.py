"""Consulta contextual por arquivo; PURL declarada não comprova instalação."""
import hashlib
import json
import re

from django.core import signing
from django.core.exceptions import ValidationError
from django.db.models import Count, OuterRef, Q, Subquery

from inventario.aplicacao.autorizacao import exigir
from inventario.aplicacao.documentos import LEITURA
from inventario.dominio.identificadores_scanner import VERSAO, comparar
from inventario.models import AchadoComponente, DocumentoInventario, IdentificadoresArquivoScanner, ItemSBOM

MAX_DOCUMENTOS_CPE = 5
MAX_COMPONENTES = 20
MAX_FONTES_CONTEXTO = 200


def _componentes_vinculados(relatorio, indice, incidencia):
    resultado = {'itens': [], 'limitado': False, 'fontes_limitadas': False, 'fontes_sha256': None}
    if (not incidencia or incidencia.ativo_id != relatorio.ativo_id or type(indice) is not int
            or not isinstance(relatorio.achados, list) or not 0 <= indice < len(relatorio.achados)):
        return resultado
    achado = relatorio.achados[indice]
    cve = achado.get('cve') if isinstance(achado, dict) else None
    if (not isinstance(cve, str) or not incidencia.vulnerabilidade.cve_id
            or incidencia.vulnerabilidade.cve_id.upper() != cve.upper()):
        return resultado
    fonte = DocumentoInventario.objects.filter(achados__pk=OuterRef('pk'), ativo_id=relatorio.ativo_id).order_by('-importado_em', '-pk')
    itens = list(AchadoComponente.objects.filter(incidencia_id=incidencia.pk,
        software__ativo_id=relatorio.ativo_id, cve_id__iexact=cve).annotate(
            fontes_total=Count('fontes', filter=Q(fontes__ativo_id=relatorio.ativo_id)),
            fonte_id=Subquery(fonte.values('pk')[:1]),
            fonte_tipo=Subquery(fonte.values('tipo')[:1]),
            fonte_origem=Subquery(fonte.values('origem')[:1]),
            fonte_escopo=Subquery(fonte.values('escopo')[:1]),
            fonte_sha256=Subquery(fonte.values('sha256')[:1]),
            fonte_importada=Subquery(fonte.values('importado_em')[:1]),
        ).order_by('software_id', 'pk').values('pk', 'software_id', 'software__nome', 'software__versao',
            'software__purl', 'fontes_total', 'fonte_id', 'fonte_tipo', 'fonte_origem', 'fonte_escopo',
            'fonte_sha256', 'fonte_importada')[:MAX_COMPONENTES + 1])
    resultado['limitado'] = len(itens) > MAX_COMPONENTES
    resultado['itens'] = [{'achado': item['pk'], 'software': item['software_id'],
                           'nome': item['software__nome'], 'versao': item['software__versao'],
                           'purl': item['software__purl'] or '',
                           'principal': item['software_id'] == incidencia.software_id,
                           'fontes': {'total': item['fontes_total'], 'recente': {
                               'documento': item['fonte_id'], 'tipo': item['fonte_tipo'],
                               'origem': item['fonte_origem'], 'escopo': item['fonte_escopo'],
                               'sha256': item['fonte_sha256'],
                               'importado_em': item['fonte_importada'].isoformat() if item['fonte_importada'] else None,
                           } if item['fonte_id'] is not None else None},
                           'comparacao': 'indisponivel'} for item in itens[:MAX_COMPONENTES]]
    if resultado['itens']:
        vinculos = AchadoComponente.fontes.through.objects.filter(
            achadocomponente_id__in=[item['achado'] for item in resultado['itens']],
            documentoinventario__ativo_id=relatorio.ativo_id).order_by('achadocomponente_id', 'documentoinventario_id')
        fontes = list(vinculos.values('achadocomponente_id', 'documentoinventario_id',
            'documentoinventario__tipo', 'documentoinventario__origem', 'documentoinventario__escopo',
            'documentoinventario__sha256', 'documentoinventario__importado_em')[:MAX_FONTES_CONTEXTO + 1])
        resultado['fontes_limitadas'] = len(fontes) > MAX_FONTES_CONTEXTO
        for fonte in fontes[:MAX_FONTES_CONTEXTO]:
            data = fonte['documentoinventario__importado_em']
            fonte['documentoinventario__importado_em'] = data.isoformat() if data else None
        resultado['fontes_sha256'] = hashlib.sha256(json.dumps(fontes[:MAX_FONTES_CONTEXTO],
            sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return resultado


def _cpes_sbom(conteudo, sha256):
    from inventario.dominio.documentos import carregar
    try:
        if (not isinstance(conteudo, str) or len(conteudo) > 2 * 1024 * 1024
                or not isinstance(sha256, str) or hashlib.sha256(conteudo.encode('utf-8')).hexdigest() != sha256):
            return {}
        _, assinatura, dados = carregar(conteudo.encode('utf-8'))
        if assinatura != sha256 or dados['tipo'] != 'SBOM':
            return {}
        cves = {item['ref']: set() for item in dados['itens']}
        for referencia, cve in dados['achados']:
            cves[referencia].add(cve)
        return {item['ref']: (item['cpe23'], cves[item['ref']]) for item in dados['itens']}
    except (ValueError, TypeError, KeyError, RecursionError, UnicodeError):
        return {}


def _comparar_cpe_sbom(declarado, cadastrado):
    """Compara apenas texto, sem interpretar regras de correspondência CPE."""
    from inventario.dominio.classificacao import validar_cpe
    try:
        if not all(isinstance(c, str) and 0 < len(c) <= 512 for c in (declarado, cadastrado)):
            return 'indisponivel'
        validar_cpe(declarado)
        validar_cpe(cadastrado)
        return 'texto_igual' if declarado == cadastrado else 'texto_diferente'
    except (ValueError, TypeError, RecursionError):
        return 'indisponivel'


def _sboms_vinculadas(relatorio, indice, incidencia):
    resultado = {'itens': [], 'limitado': False, 'cpe_limitado': False}
    achado = relatorio.achados[indice] if type(indice) is int and isinstance(relatorio.achados, list) and 0 <= indice < len(relatorio.achados) else None
    cve = achado.get('cve') if isinstance(achado, dict) else None
    if (not incidencia or not incidencia.software_id or incidencia.ativo_id != relatorio.ativo_id
            or incidencia.software.ativo_id != relatorio.ativo_id or not isinstance(cve, str)
            or not incidencia.vulnerabilidade.cve_id or incidencia.vulnerabilidade.cve_id.upper() != cve.upper()):
        return resultado
    itens = list(ItemSBOM.objects.filter(software_id=incidencia.software_id,
        documento__ativo_id=relatorio.ativo_id, documento__tipo='SBOM').order_by('-documento_id', 'pk')
        .values('documento_id', 'documento__sha256', 'documento__escopo', 'referencia')[:21])
    resultado['limitado'] = len(itens) > 20
    itens = itens[:20]
    documentos_ordenados = list(dict.fromkeys(item['documento_id'] for item in itens))
    resultado['cpe_limitado'] = len(documentos_ordenados) > MAX_DOCUMENTOS_CPE
    cpes = {pk: _cpes_sbom(conteudo, sha256) for pk, conteudo, sha256 in
            DocumentoInventario.objects.filter(pk__in=documentos_ordenados[:MAX_DOCUMENTOS_CPE]).values_list('pk', 'conteudo', 'sha256')}
    def apresentar(item):
        dados = cpes.get(item['documento_id'], {}).get(item['referencia'])
        return {'documento': item['documento_id'], 'sha256': item['documento__sha256'],
                'escopo': item['documento__escopo'], 'referencia': item['referencia'],
                'cpe': _comparar_cpe_sbom(dados[0] if dados else None, incidencia.software.cpe23),
                'declara_cve': cve.upper() in dados[1] if dados else None}

    resultado['itens'] = [apresentar(item) for item in itens]
    return resultado


def _fotografia(usuario, relatorio, indice, revisao_id, sha256, incidencia, identidade):
    achado = relatorio.achados[indice] if isinstance(relatorio.achados, list) and 0 <= indice < len(relatorio.achados) else {}
    achado = achado if isinstance(achado, dict) else {}
    return {'usuario': usuario.pk, 'relatorio': relatorio.pk, 'indice': indice,
            'revisao': revisao_id, 'arquivo': sha256.strip().lower(),
            'ativo_relatorio': relatorio.ativo_id,
            'achado': {k: achado.get(k) for k in ('cve', 'pacote', 'versao')},
            'incidencia': incidencia.pk if incidencia else '',
            'software': incidencia.software_id if incidencia else None,
            'ativo': incidencia.ativo_id if incidencia else None,
            'vulnerabilidade': incidencia.vulnerabilidade_id if incidencia else None,
            'cve': incidencia.vulnerabilidade.cve_id if incidencia else None,
            'versao_afetada': incidencia.versao_afetada if incidencia else None,
            'nome_software': incidencia.software.nome if incidencia and incidencia.software_id else None,
            'versao_software': incidencia.software.versao if incidencia and incidencia.software_id else None,
            'cpe_software': incidencia.software.cpe23 if incidencia and incidencia.software_id else None,
            'ativo_software': incidencia.software.ativo_id if incidencia and incidencia.software_id else None,
            'estado': identidade['estado'], 'purls': identidade['purls'],
            'cadastro': identidade['cadastro'],
            'motivos': identidade.get('motivos_ambiguidade', []),
            'componentes_sha256': hashlib.sha256(json.dumps(identidade['componentes'], sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
            'sbom_sha256': hashlib.sha256(json.dumps(identidade['sboms'], sort_keys=True, ensure_ascii=False).encode()).hexdigest()}


def assinar_contexto(usuario, relatorio, indice, revisao_id, sha256, incidencia, identidade):
    return signing.dumps(_fotografia(usuario, relatorio, indice, revisao_id, sha256, incidencia, identidade),
                         salt='scanner.identidade.decisao.v1', compress=True)


def verificar_contexto(token, usuario, relatorio, indice, revisao_id, sha256, incidencia):
    try:
        salvo = signing.loads(token, salt='scanner.identidade.decisao.v1', max_age=1800)
    except (signing.BadSignature, TypeError):
        raise ValidationError('Confira novamente a identidade do arquivo e da incidência antes de decidir.') from None
    atual = consultar(usuario, relatorio, indice, sha256, incidencia)
    if salvo != _fotografia(usuario, relatorio, indice, revisao_id, sha256, incidencia, atual):
        raise ValidationError('A identidade ou a seleção mudou; confira novamente antes de decidir.')


def consultar(usuario, relatorio, indice, sha256, incidencia=None):
    exigir(usuario, *LEITURA)
    resultado = {'estado': 'sem_arquivo', 'arquivo': None, 'purls': [], 'cadastro': '',
                 'sboms': _sboms_vinculadas(relatorio, indice, incidencia),
                 'componentes': _componentes_vinculados(relatorio, indice, incidencia),
                 'cpe_cadastrado': (incidencia.software.cpe23 if incidencia and incidencia.software_id
                                    and incidencia.ativo_id == relatorio.ativo_id
                                    and incidencia.software.ativo_id == relatorio.ativo_id else '')}
    if type(indice) is not int or indice < 0:
        return resultado
    if not isinstance(sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', sha256.lower()):
        return resultado
    arquivo = relatorio.arquivos_origem.filter(sha256_arquivo=sha256.lower()).first()
    if not arquivo:
        return resultado
    resultado.update(arquivo=arquivo, estado='nao_coletado')
    from inventario.aplicacao.scanner_osv import VERSAO_PURL_OSV, VERSOES_PURL_OSV_ANTERIORES
    from inventario.aplicacao.scanner_grype import VERSAO_PURL_GRYPE, VERSOES_PURL_GRYPE_ANTERIORES
    versoes = ((VERSAO_PURL_OSV, *VERSOES_PURL_OSV_ANTERIORES) if relatorio.formato == 'osv'
               else (VERSAO_PURL_GRYPE, *VERSOES_PURL_GRYPE_ANTERIORES) if relatorio.formato == 'grype' else (VERSAO,))
    metadados = IdentificadoresArquivoScanner.objects.filter(arquivo=arquivo, versao__in=versoes).first()
    if not metadados or not isinstance(metadados.dados, dict):
        return resultado
    if metadados.dados.get('estado') != 'analisado' or not isinstance(metadados.dados.get('achados'), dict):
        resultado['estado'] = 'incompativel'
        return resultado
    registro = metadados.dados['achados'].get(str(indice))
    for componente in resultado['componentes']['itens']:
        componente['comparacao'] = comparar(registro, componente['purl'], componente['versao'])
    cadastro = ''
    versao_cadastro = None
    achado = relatorio.achados[indice] if isinstance(relatorio.achados, list) and 0 <= indice < len(relatorio.achados) else None
    cve = achado.get('cve') if isinstance(achado, dict) else None
    if (incidencia and isinstance(cve, str) and incidencia.vulnerabilidade.cve_id
            and incidencia.vulnerabilidade.cve_id.upper() == cve.upper()
            and incidencia.ativo_id == relatorio.ativo_id and incidencia.software_id
            and incidencia.software.ativo_id == relatorio.ativo_id):
        cadastro = incidencia.software.purl or ''
        versao_cadastro = incidencia.software.versao
    estado = comparar(registro, cadastro, versao_cadastro)
    resultado.update(estado=estado, cadastro=cadastro)
    if estado == 'ambiguo':
        motivos = []
        if len(registro['purls']) > 1:
            motivos.append('PURLs distintas no mesmo achado')
        if registro['ausentes']:
            motivos.append('Ocorrências sem PURL')
        if registro['nao_suportadas']:
            motivos.append('Ocorrências com PURL fora do perfil suportado')
        if registro['excedidas']:
            motivos.append('Limite de PURLs distintas excedido')
        resultado['motivos_ambiguidade'] = motivos
    if estado != 'indisponivel' and isinstance(registro, dict) and isinstance(registro.get('purls'), list) and len(registro['purls']) <= 8:
        if all(isinstance(p, str) and len(p) <= 512 for p in registro['purls']):
            resultado['purls'] = registro['purls']
    return resultado
