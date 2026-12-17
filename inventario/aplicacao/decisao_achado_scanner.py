"""Vínculo e decisão de triagem humana; nunca modifica uma incidência existente."""
import uuid
import re

from django.core.exceptions import ValidationError
from django.db import transaction

from inventario.aplicacao.documentos import autorizar
from inventario.infraestrutura.auditoria import registrar_evento, travar_escrita, usar_usuario
from inventario.models import (Ativo, DecisaoAchadoScanner, Incidencia, RevisaoAchadoScanner,
                               Vulnerabilidade)


def contexto_divergente(registro, incidencia, relatorio):
    indice = registro.revisao.indice
    achado = relatorio.achados[indice] if isinstance(relatorio.achados, list) and 0 <= indice < len(relatorio.achados) else None
    cve = achado.get('cve') if isinstance(achado, dict) else None
    return (relatorio.ativo_id != incidencia.ativo_id or not isinstance(cve, str)
            or not incidencia.vulnerabilidade.cve_id or cve.upper() != incidencia.vulnerabilidade.cve_id.upper()
            or bool(registro.arquivo_id and registro.arquivo.relatorio_id != relatorio.pk))


@transaction.atomic
def decidir(usuario, revisao_id, incidencia_id, criar_sugestao, decisao, justificativa, arquivo_sha256='', contexto_identidade=None):
    travar_escrita()
    usuario = autorizar(usuario)
    revisao = RevisaoAchadoScanner.objects.select_related('relatorio').get(pk=revisao_id)
    relatorio = revisao.relatorio
    ultima = RevisaoAchadoScanner.objects.filter(relatorio=relatorio, indice=revisao.indice).order_by('-pk').first()
    if (not ultima or ultima.pk != revisao.pk or not isinstance(relatorio.achados, list)
            or not 0 <= revisao.indice < len(relatorio.achados)):
        raise ValidationError('A revisão mudou ou o achado não está disponível; recarregue a página.')
    if decisao not in dict(DecisaoAchadoScanner.DECISOES):
        raise ValidationError('Escolha uma decisão válida.')
    if (decisao == 'TRATAR' and revisao.classificacao != 'APLICAVEL'
            or decisao == 'NAO_APLICAVEL' and revisao.classificacao != 'NAO_APLICAVEL'):
        raise ValidationError('A decisão deve corresponder à classificação da revisão atual.')
    if not isinstance(justificativa, str) or not justificativa.strip() or len(justificativa.strip()) > 500:
        raise ValidationError('Informe justificativa de até 500 caracteres.')
    if type(criar_sugestao) is not bool or bool(incidencia_id) == criar_sugestao:
        raise ValidationError('Selecione uma incidência existente ou solicite uma sugestão.')
    if not isinstance(arquivo_sha256, str):
        raise ValidationError('Hash do arquivo inválido.')
    arquivo_sha256 = arquivo_sha256.strip().lower()
    if arquivo_sha256 and not re.fullmatch(r'[0-9a-f]{64}', arquivo_sha256):
        raise ValidationError('O hash do arquivo deve ter 64 caracteres hexadecimais.')
    arquivo = relatorio.arquivos_origem.filter(sha256_arquivo=arquivo_sha256).first() if arquivo_sha256 else None
    if arquivo_sha256 and not arquivo:
        raise ValidationError('O hash não pertence aos arquivos registrados para este relatório.')
    if not arquivo and relatorio.arquivos_origem.exists():
        raise ValidationError('Selecione o hash de um arquivo registrado para esta decisão.')
    achado = relatorio.achados[revisao.indice]
    cve = achado.get('cve', '') if isinstance(achado, dict) else ''
    if not isinstance(cve, str) or not cve:
        raise ValidationError('O achado não contém uma CVE utilizável.')
    if contexto_identidade is not None:
        from inventario.aplicacao.identidade_scanner import verificar_contexto
        candidata = (Incidencia.objects.select_related('vulnerabilidade', 'software').get(pk=incidencia_id)
                     if incidencia_id else None)
        verificar_contexto(contexto_identidade, usuario, relatorio, revisao.indice, revisao.pk, arquivo_sha256, candidata)
    with usar_usuario(usuario):
        if criar_sugestao:
            if revisao.classificacao != 'APLICAVEL' or decisao != 'TRATAR':
                raise ValidationError('Criar sugestão exige revisão aplicável e decisão de tratar.')
            ativo = Ativo.objects.get(pk=relatorio.ativo_id)
            if ativo.status in ('INATIVO', 'BAIXADO'):
                raise ValidationError('O ativo precisa estar ativo ou em manutenção.')
            candidatas = list(Vulnerabilidade.objects.filter(cve_id__iexact=cve).order_by('pk')[:2])
            if not candidatas:
                raise ValidationError('Cadastre primeiro a CVE no inventário antes de criar a sugestão.')
            if len(candidatas) > 1:
                raise ValidationError('Há mais de um cadastro para esta CVE; regularize o catálogo antes de criar a sugestão.')
            vulnerabilidade = candidatas[0]
            incidencia, _ = Incidencia.objects.get_or_create(ativo=ativo, vulnerabilidade=vulnerabilidade,
                defaults={'id': 'INC-' + uuid.uuid4().hex[:24].upper(), 'status': 'SUGERIDA',
                          'observacoes': 'Sugestão criada por decisão humana sobre achado de scanner; confirmar componente e aplicabilidade.'})
        else:
            incidencia = Incidencia.objects.select_related('vulnerabilidade').get(pk=incidencia_id)
        if (incidencia.ativo_id != relatorio.ativo_id or not incidencia.vulnerabilidade.cve_id
                or incidencia.vulnerabilidade.cve_id.upper() != cve.upper()):
            raise ValidationError('A incidência deve ter o mesmo ativo e CVE do achado.')
        existente = DecisaoAchadoScanner.objects.filter(revisao=revisao, incidencia=incidencia).first()
        if existente:
            if (existente.decisao == decisao and existente.justificativa == justificativa.strip()
                    and existente.arquivo_id == (arquivo.pk if arquivo else None)):
                return existente
            raise ValidationError('Esta revisão já possui decisão para a incidência; registre outra revisão para mudar a decisão.')
        registro = DecisaoAchadoScanner.objects.create(revisao=revisao, arquivo=arquivo, incidencia=incidencia,
            decisao=decisao, justificativa=justificativa.strip(), autor=usuario)
        registrar_evento('DECIDIR_ACHADO_SCANNER', 'DecisaoAchadoScanner', registro.pk,
            {'revisao': revisao.pk, 'arquivo': arquivo.pk if arquivo else None, 'incidencia': incidencia.pk, 'decisao': decisao})
    return registro
