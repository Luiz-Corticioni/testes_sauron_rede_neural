"""Revisão humana local de referências; não altera CVEs nem incidências."""
import hashlib
import json
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from inventario.aplicacao.documentos import autorizar
from inventario.dominio.documentos import carregar, cve, texto
from inventario.infraestrutura.auditoria import registrar_evento, travar_escrita, usar_usuario
from inventario.models import AvisoSBOM, RevisaoAliasSBOM


def contexto_aviso(aviso):
    item, doc = aviso.item, aviso.item.documento
    software = item.software
    if not aviso.identificador.startswith('GHSA-') or not software or software.ativo_id != doc.ativo_id:
        raise ValidationError('Aviso ou componente incompatível com a revisão.')
    bruto = doc.conteudo.encode('utf-8')
    if hashlib.sha256(bruto).hexdigest() != doc.sha256:
        raise ValidationError('Integridade do documento divergente; revisão indisponível.')
    try:
        dados = carregar(bruto)[2]
        registro = next((r for r in dados.get('referencias_avisos', [])
                         if r['ref'] == item.referencia and r['identificador'] == aviso.identificador), None)
        componente = next((r for r in dados.get('itens', []) if r['ref'] == item.referencia), None)
    except ValueError as erro:
        raise ValidationError('Documento incompatível com a revisão.') from erro
    if (not registro or not componente or registro['cves'] != aviso.cves_referenciadas
            or componente['purl'] != software.purl or componente['versao'] != software.versao):
        raise ValidationError('Índice ou componente diverge do documento; revisão indisponível.')
    contexto = {'documento': doc.pk, 'sha256': doc.sha256, 'item': item.pk,
                'referencia': item.referencia, 'software': software.pk, 'purl': software.purl,
                'versao': software.versao, 'aviso': aviso.pk, 'identificador': aviso.identificador,
                'cves': registro['cves']}
    return hashlib.sha256(json.dumps(contexto, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


@transaction.atomic
def revisar_alias(aviso_id, cve_id, classificacao, justificativa, contexto, confirmacao_id, usuario):
    usuario = autorizar(usuario)
    travar_escrita()
    usuario = autorizar(usuario)
    aviso = AvisoSBOM.objects.select_for_update().get(pk=aviso_id)
    atual = contexto_aviso(aviso)
    if contexto != atual:
        raise ValidationError('O contexto mudou; abra novamente a revisão.')
    try:
        codigo = cve(cve_id)
        motivo = texto(justificativa, 500)
        confirmacao = UUID(str(confirmacao_id))
    except (ValueError, TypeError, AttributeError) as erro:
        raise ValidationError('Informe CVE, justificativa e confirmação válidas.') from erro
    if codigo not in aviso.cves_referenciadas:
        raise ValidationError('A CVE não está entre as referências deste aviso.')
    if classificacao not in dict(RevisaoAliasSBOM.CLASSIFICACOES):
        raise ValidationError('Classificação inválida.')
    existente = RevisaoAliasSBOM.objects.filter(confirmacao_id=confirmacao).first()
    if existente:
        if (existente.aviso_id, existente.cve_id, existente.classificacao, existente.justificativa,
                existente.contexto_sha256, existente.autor_id) != (aviso.pk, codigo, classificacao, motivo, atual, usuario.pk):
            raise ValidationError('Confirmação já utilizada com outros dados.')
        return existente, False
    with usar_usuario(usuario):
        revisao = RevisaoAliasSBOM.objects.create(aviso=aviso, cve_id=codigo, classificacao=classificacao,
            justificativa=motivo, contexto_sha256=atual, confirmacao_id=confirmacao, autor=usuario)
        registrar_evento('REVISAR_ALIAS_SBOM', 'RevisaoAliasSBOM', revisao.pk,
                         {'aviso': aviso.pk, 'cve': codigo, 'classificacao': classificacao, 'contexto': atual,
                          'justificativa_sha256': hashlib.sha256(motivo.encode('utf-8')).hexdigest()})
    return revisao, True
