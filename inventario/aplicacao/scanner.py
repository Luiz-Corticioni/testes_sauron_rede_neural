"""Perfil restrito de relatório Trivy JSON, sem executar scanner ou consultar rede."""
import hashlib
import json
import logging
import re
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from inventario.aplicacao.documentos import autorizar
from inventario.dominio.contrato_scanner import ResultadoExtracaoScanner
from inventario.dominio.observacoes import numero_json_finito, pares_unicos, rejeitar_constante
from inventario.infraestrutura.auditoria import registrar_evento, travar_escrita, usar_usuario
from inventario.models import ArquivoRelatorioScanner, Ativo, IdentificadoresArquivoScanner, RelatorioScanner, RevisaoAchadoScanner

LIMITE = 2 * 1024 * 1024
LOGGER = logging.getLogger(__name__)


def registrar_falha(formato, etapa, usuario):
    """Auditoria sanitizada e de melhor esforço; não substitui a falha original."""
    from inventario.infraestrutura.falhas_importacao import registrar as registrar_diagnostico
    registrar_diagnostico('scanner', formato, etapa)
    try:
        with transaction.atomic():
            travar_escrita()
            usuario = autorizar(usuario)
            with usar_usuario(usuario):
                registrar_evento('FALHA_SCANNER', 'ImportacaoScanner', 'lote', {
                    'formato': formato if formato in ('trivy', 'osv', 'grype') else 'desconhecido',
                    'etapa': etapa if etapa in ('formulario', 'previa', 'gravacao') else 'desconhecida',
                    'erro': 'ARQUIVO_OU_CONTEXTO_INVALIDO' if etapa in ('formulario', 'previa') else 'IMPORTACAO_NAO_CONCLUIDA',
                })
    except (DatabaseError, PermissionDenied):
        LOGGER.warning('Não foi possível auditar uma falha de scanner.')


def _achado_trivy(item):
    cve, nome, versao = (item.get(k) for k in ("VulnerabilityID", "PkgName", "InstalledVersion"))
    if not all(isinstance(v, str) for v in (cve, nome, versao)) or not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,21}", cve) or not nome or not versao or len(nome) > 200 or len(versao) > 200:
        return None
    return cve, nome, versao


def identificar_grupos_trivy(conteudo):
    """Retém hashes de alvos e achados por grupo somente com cobertura explícita."""
    doc = json.loads(conteudo.decode("utf-8"), object_pairs_hook=pares_unicos,
                     parse_constant=rejeitar_constante, parse_float=numero_json_finito)
    grupos = doc.get("Results")
    if not isinstance(grupos, list) or not grupos:
        return "", []
    resultado, alvos = [], set()
    for grupo in grupos:
        if not isinstance(grupo, dict) or not isinstance(grupo.get("Vulnerabilities"), list):
            return "", []
        campos = [grupo.get(chave, "") for chave in ("Target", "Class", "Type")]
        if not all(isinstance(campo, str) for campo in campos) or not campos[0].strip() or campos[0] in alvos:
            return "", []
        alvos.add(campos[0])
        resumo = hashlib.sha256(json.dumps(campos, ensure_ascii=False).encode("utf-8")).hexdigest()
        achados = {_achado_trivy(item) for item in grupo["Vulnerabilities"]}
        achados.discard(None)
        resultado.append({"alvo_sha256": resumo, "achados": [list(item) for item in sorted(achados)]})
    resultado.sort(key=lambda grupo: grupo["alvo_sha256"])
    hashes = [grupo["alvo_sha256"] for grupo in resultado]
    identidade = hashes[0] if len(hashes) == 1 else hashlib.sha256(json.dumps(hashes).encode("utf-8")).hexdigest()
    return identidade, resultado


def extrair(conteudo):
    if not isinstance(conteudo, bytes) or len(conteudo) > LIMITE:
        raise ValidationError("Arquivo inválido ou maior que 2 MB.")
    try:
        doc = json.loads(conteudo.decode("utf-8"), object_pairs_hook=pares_unicos,
                         parse_constant=rejeitar_constante, parse_float=numero_json_finito)
        if not isinstance(doc, dict) or doc.get("SchemaVersion") != 2 or not isinstance(doc.get("Results", []), list):
            raise ValidationError("Esperado relatório Trivy JSON SchemaVersion 2.")
        data = parse_datetime(doc.get("CreatedAt", ""))
        if data is None or timezone.is_naive(data):
            raise ValidationError("O relatório deve informar CreatedAt com fuso horário.")
        achados, ignorados = set(), 0
        resultados = doc.get("Results", [])
        if len(resultados) > 500:
            raise ValidationError("Muitos grupos de resultados.")
        total = 0
        for grupo in resultados:
            if not isinstance(grupo, dict) or not isinstance(grupo.get("Vulnerabilities", []), list):
                raise ValidationError("Grupo de vulnerabilidades inválido.")
            for item in grupo.get("Vulnerabilities", []):
                total += 1
                if total > 5000 or not isinstance(item, dict):
                    raise ValidationError("Limite de 5.000 achados excedido ou achado inválido.")
                achado = _achado_trivy(item)
                if achado is None:
                    ignorados += 1
                    continue
                achados.add(achado)
        dados = [{"cve": c, "pacote": n, "versao": v} for c, n, v in sorted(achados)]
        assinatura = hashlib.sha256(json.dumps({"data": data.isoformat(), "achados": dados, "ignorados": ignorados}, sort_keys=True).encode()).hexdigest()
        return data, dados, ignorados, assinatura
    except (UnicodeDecodeError, ValueError, TypeError, RecursionError) as erro:
        raise ValidationError("Relatório JSON inválido.") from erro


def extrair_relatorio(conteudo, formato='trivy', observado_em=''):
    if formato == 'trivy':
        resultado = extrair(conteudo)
    elif formato == 'osv':
        from inventario.aplicacao.scanner_osv import extrair_osv
        resultado = extrair_osv(conteudo, observado_em)
    elif formato == 'grype':
        from inventario.aplicacao.scanner_grype import extrair_grype
        resultado = extrair_grype(conteudo, observado_em)
    else:
        raise ValidationError('Formato de scanner não suportado.')
    return ResultadoExtracaoScanner(*resultado)


def gravar(ativo_id, escopo, origem, conteudo, usuario, formato='trivy', observado_em=''):
    from inventario.infraestrutura.estado_consultas_fontes import registrar_estado

    try:
        resultado = _gravar(ativo_id, escopo, origem, conteudo, usuario, formato, observado_em)
    except (ValidationError, ObjectDoesNotExist, DatabaseError, OSError):
        registrar_estado("scanner", "falha")
        registrar_falha(formato, 'gravacao', usuario)
        raise
    transaction.on_commit(lambda: registrar_estado("scanner", "resposta"))
    return resultado


@transaction.atomic
def _gravar(ativo_id, escopo, origem, conteudo, usuario, formato='trivy', observado_em=''):
    usuario = autorizar(usuario)
    data, achados, ignorados, assinatura = extrair_relatorio(conteudo, formato, observado_em)
    alvo_sha256, grupos = identificar_grupos_trivy(conteudo) if formato == 'trivy' else ('', [])
    if formato == 'trivy':
        from inventario.dominio.identificadores_scanner import extrair_trivy
        identificadores = extrair_trivy(conteudo, achados)
    if formato == 'osv':
        from inventario.aplicacao.scanner_osv import extrair_purls_osv
        identificadores = extrair_purls_osv(conteudo, achados)
        origem = f'OSV-Scanner: {origem}'
        if len(origem) > 200:
            raise ValidationError('A origem é muito longa; use até 187 caracteres para OSV-Scanner.')
    if formato == 'grype':
        from inventario.aplicacao.scanner_grype import extrair_purls_grype
        identificadores = extrair_purls_grype(conteudo, achados)
        origem = f'Grype: {origem}'
        if len(origem) > 200:
            raise ValidationError('A origem é muito longa; use até 193 caracteres para Grype.')
    travar_escrita()
    usuario = autorizar(usuario)
    ativo = Ativo.objects.get(pk=ativo_id)
    if ativo.status in ("INATIVO", "BAIXADO"):
        raise ValidationError("Selecione um ativo ativo ou em manutenção.")
    with usar_usuario(usuario):
        relatorio, novo = RelatorioScanner.objects.get_or_create(ativo=ativo, escopo=escopo, origem=origem, sha256=assinatura,
            defaults={"observado_em": data, "achados": achados, "ignorados": ignorados, "importado_por": usuario,
                      "formato": formato, "alvo_sha256": alvo_sha256, "grupos_comparacao": grupos})
        if not novo and relatorio.formato != 'legado' and (relatorio.formato != formato or relatorio.alvo_sha256 != alvo_sha256):
            raise ValidationError("Relatório equivalente já importado com outro alvo ou formato; revise a procedência.")
        if not novo and relatorio.grupos_comparacao and relatorio.grupos_comparacao != grupos:
            raise ValidationError("Relatório equivalente já importado com associação de achados a alvos diferente.")
        if not novo and relatorio.achados != achados:
            raise ValidationError('O conteúdo normalizado não corresponde ao relatório registrado.')
        arquivo, arquivo_novo = ArquivoRelatorioScanner.objects.get_or_create(relatorio=relatorio,
            sha256_arquivo=hashlib.sha256(conteudo).hexdigest(), defaults={'recebido_por': usuario})
        identificadores_novos = False
        reconciliados = False
        if formato in ('trivy', 'osv', 'grype'):
            from inventario.aplicacao.scanner_grype import VERSAO_PURL_GRYPE, VERSOES_PURL_GRYPE_ANTERIORES
            from inventario.aplicacao.scanner_osv import VERSAO_PURL_OSV, VERSOES_PURL_OSV_ANTERIORES
            from inventario.dominio.identificadores_scanner import VERSAO
            versao_atual = {'trivy': VERSAO, 'osv': VERSAO_PURL_OSV, 'grype': VERSAO_PURL_GRYPE}[formato]
            metadados, identificadores_novos = IdentificadoresArquivoScanner.objects.get_or_create(arquivo=arquivo,
                defaults={'dados': identificadores, 'versao': versao_atual})
            atualizados = (not identificadores_novos and (
                (formato == 'osv' and metadados.versao in VERSOES_PURL_OSV_ANTERIORES)
                or (formato == 'grype' and metadados.versao in VERSOES_PURL_GRYPE_ANTERIORES)))
            reconciliados = (not identificadores_novos and metadados.versao == versao_atual
                             and metadados.dados != identificadores)
            if atualizados or reconciliados:
                metadados.versao, metadados.dados = versao_atual, identificadores
                metadados.save(update_fields=['versao', 'dados'])
            if formato in ('trivy', 'osv', 'grype') and metadados.versao == versao_atual and metadados.dados == identificadores:
                from inventario.aplicacao.aliases_scanner import _indexar
                _indexar(arquivo)
        else:
            atualizados = False
        registrar_evento("IMPORTAR_SCANNER", "RelatorioScanner", relatorio.pk, {"novo": novo, "achados": len(achados),
            "ignorados": ignorados, "arquivo_novo": arquivo_novo, 'identificadores_novos': identificadores_novos,
            'identificadores_atualizados': atualizados, 'identificadores_reconciliados': reconciliados})
    return relatorio, novo


@transaction.atomic
def revisar(relatorio_id, indice, classificacao, justificativa, usuario):
    usuario = autorizar(usuario)
    travar_escrita()
    usuario = autorizar(usuario)
    relatorio = RelatorioScanner.objects.get(pk=relatorio_id)
    if type(indice) is not int or not 0 <= indice < len(relatorio.achados):
        raise ValidationError("Achado não encontrado.")
    revisao = RevisaoAchadoScanner(relatorio=relatorio, indice=indice, classificacao=classificacao,
                                   justificativa=justificativa, autor=usuario)
    revisao.full_clean()
    with usar_usuario(usuario):
        revisao.save()
        registrar_evento("REVISAR_SCANNER", "RelatorioScanner", relatorio.pk,
                         {"indice": indice, "classificacao": classificacao, "revisao": revisao.pk})
    return revisao
