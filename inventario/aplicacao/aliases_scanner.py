"""Índice e revisão de declarações preservadas por arquivo, sem criar incidências."""
import hashlib
import json
import re
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from inventario.aplicacao.documentos import autorizar
from inventario.aplicacao.scanner_grype import VERSAO_PURL_GRYPE
from inventario.aplicacao.scanner_osv import VERSAO_PURL_OSV
from inventario.dominio.identificadores_scanner import VERSAO as VERSAO_PURL_TRIVY
from inventario.dominio.documentos import ADVISORY, texto
from inventario.infraestrutura.auditoria import registrar_evento, travar_escrita, usar_usuario
from inventario.models import AliasScanner, ArquivoRelatorioScanner, IdentificadoresArquivoScanner, RevisaoAliasScanner


def _hash(valor):
    return hashlib.sha256(json.dumps(valor, sort_keys=True, ensure_ascii=True, separators=(',', ':')).encode()).hexdigest()


def pares_arquivo(arquivo):
    formato = arquivo.relatorio.formato
    versao = {'osv': VERSAO_PURL_OSV, 'grype': VERSAO_PURL_GRYPE, 'trivy': VERSAO_PURL_TRIVY}.get(formato)
    meta = IdentificadoresArquivoScanner.objects.filter(arquivo=arquivo, versao=versao).first() if versao else None
    if not meta or not isinstance(meta.dados, dict):
        raise ValidationError('Metadados atuais indisponíveis; reimporte o arquivo original.')
    if formato == 'trivy' and meta.dados.get('versao_pares') != 'sauron.trivy-alias/1':
        raise ValidationError('Pares Trivy não coletados; reimporte o arquivo original.')
    pares = meta.dados.get('pares_ghsa_cve')
    if not isinstance(pares, list) or len(pares) > 5000:
        raise ValidationError('Pares de scanner ausentes ou inválidos; reimporte o arquivo original.')
    resultado = {}
    for par in pares:
        campos = {'ghsa', 'cve', 'pacote', 'versao'} | ({'alvo_sha256'} if formato == 'trivy' else set())
        if (not isinstance(par, dict) or set(par) != campos
                or not all(isinstance(par[c], str) and 0 < len(par[c]) <= 200
                           and not any(ord(x) < 32 or ord(x) == 127 for x in par[c]) for c in ('ghsa', 'cve', 'pacote', 'versao'))
                or (formato == 'trivy' and (not isinstance(par['alvo_sha256'], str)
                    or not re.fullmatch(r'(?:[0-9a-f]{64})?', par['alvo_sha256'])))
                or not par['ghsa'].startswith('GHSA-') or not ADVISORY.fullmatch(par['ghsa'])
                or par['ghsa'] != par['ghsa'].upper()
                or not re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,21}', par['cve'])):
            raise ValidationError('Par de scanner inválido; indexação recusada.')
        chave = _hash(par)
        if chave in resultado:
            raise ValidationError('Par de scanner repetido; indexação recusada.')
        resultado[chave] = par
    return meta, resultado


def _par_indexado(alias, formato):
    par = {'ghsa': alias.ghsa, 'cve': alias.cve, 'pacote': alias.pacote, 'versao': alias.versao}
    if formato == 'trivy':
        par['alvo_sha256'] = alias.alvo_sha256
    elif alias.alvo_sha256:
        raise ValidationError('Índice contém alvo incompatível com o formato.')
    return par


def _indexar(arquivo):
    _, esperados = pares_arquivo(arquivo)
    existentes = {alias.chave: alias for alias in AliasScanner.objects.filter(arquivo=arquivo)}
    for chave, alias in existentes.items():
        par = _par_indexado(alias, arquivo.relatorio.formato)
        if chave not in esperados or par != esperados[chave]:
            raise ValidationError('Índice diverge dos metadados; revisão necessária.')
    novos = [AliasScanner(arquivo=arquivo, chave=chave, **par) for chave, par in esperados.items() if chave not in existentes]
    AliasScanner.objects.bulk_create(novos, batch_size=200)
    return len(novos)


@transaction.atomic
def indexar_arquivo(arquivo_id, usuario):
    usuario = autorizar(usuario)
    travar_escrita()
    usuario = autorizar(usuario)
    arquivo = ArquivoRelatorioScanner.objects.select_for_update().get(pk=arquivo_id)
    novos = _indexar(arquivo)
    with usar_usuario(usuario):
        registrar_evento('INDEXAR_ALIASES_SCANNER', 'ArquivoRelatorioScanner', arquivo.pk, {'novos': novos})
    return novos


def contexto_alias(alias):
    arquivo = alias.arquivo
    meta, pares = pares_arquivo(arquivo)
    par = _par_indexado(alias, arquivo.relatorio.formato)
    if _hash(par) != alias.chave or pares.get(alias.chave) != par:
        raise ValidationError('Índice diverge dos metadados; revisão indisponível.')
    relatorio = arquivo.relatorio
    return _hash({'arquivo': arquivo.pk, 'arquivo_sha256': arquivo.sha256_arquivo,
                  'relatorio': relatorio.pk, 'ativo': relatorio.ativo_id, 'origem': relatorio.origem,
                  'escopo': relatorio.escopo, 'observado_em': relatorio.observado_em.isoformat(),
                  'relatorio_sha256': relatorio.sha256,
                  'meta_versao': meta.versao, 'meta_sha256': _hash(meta.dados), 'par': par})


@transaction.atomic
def revisar_alias(alias_id, classificacao, justificativa, contexto, confirmacao_id, usuario):
    usuario = autorizar(usuario)
    travar_escrita()
    usuario = autorizar(usuario)
    alias = AliasScanner.objects.select_for_update().get(pk=alias_id)
    atual = contexto_alias(alias)
    if contexto != atual:
        raise ValidationError('O contexto mudou; abra novamente a revisão.')
    try:
        motivo, confirmacao = texto(justificativa, 500), UUID(str(confirmacao_id))
    except (ValueError, TypeError, AttributeError) as erro:
        raise ValidationError('Justificativa ou confirmação inválida.') from erro
    if classificacao not in dict(RevisaoAliasScanner.CLASSIFICACOES):
        raise ValidationError('Classificação inválida.')
    existente = RevisaoAliasScanner.objects.filter(confirmacao_id=confirmacao).first()
    if existente:
        if (existente.alias_id, existente.classificacao, existente.justificativa, existente.contexto_sha256,
                existente.autor_id) != (alias.pk, classificacao, motivo, atual, usuario.pk):
            raise ValidationError('Confirmação já utilizada com outros dados.')
        return existente, False
    with usar_usuario(usuario):
        revisao = RevisaoAliasScanner.objects.create(alias=alias, classificacao=classificacao, justificativa=motivo,
            contexto_sha256=atual, confirmacao_id=confirmacao, autor=usuario)
        registrar_evento('REVISAR_ALIAS_SCANNER', 'RevisaoAliasScanner', revisao.pk,
            {'alias': alias.pk, 'contexto': atual, 'classificacao': classificacao,
             'justificativa_sha256': hashlib.sha256(motivo.encode()).hexdigest()})
    return revisao, True
