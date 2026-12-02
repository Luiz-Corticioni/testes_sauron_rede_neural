"""Compara declarações arquivadas, sem inferir instalação ou correção."""
from django.core.exceptions import ValidationError

from inventario.aplicacao.autorizacao import exigir
from inventario.aplicacao.documentos import LEITURA
from inventario.dominio.documentos import carregar


def interpretar(documento):
    try:
        _, assinatura, dados = carregar(documento.conteudo.encode("utf-8"))
    except (ValueError, UnicodeError) as erro:
        raise ValidationError("Documento arquivado inválido; consulte a auditoria.") from erro
    if assinatura != documento.sha256:
        raise ValidationError("Integridade do documento divergente; consulte a auditoria.")
    if dados["tipo"] != "SBOM" or documento.tipo != "SBOM":
        raise ValidationError("A comparação exige dois documentos SBOM CycloneDX.")
    refs = {item["ref"]: item["purl"] for item in dados["itens"]}
    componentes = set(refs.values())
    achados = {(refs[ref], cve) for ref, cve in dados["achados"]}
    return componentes, achados


def comparar(antigo, atual, usuario):
    exigir(usuario, *LEITURA)
    if antigo.pk == atual.pk:
        raise ValidationError("Selecione dois documentos distintos.")
    if antigo.ativo_id != atual.ativo_id or antigo.escopo != atual.escopo:
        raise ValidationError("Os documentos devem pertencer ao mesmo ativo e escopo declarado.")
    componentes_a, achados_a = interpretar(antigo)
    componentes_b, achados_b = interpretar(atual)
    return {
        "antigo": antigo, "atual": atual,
        "origens_diferentes": antigo.origem != atual.origem,
        "componentes_novos": sorted(componentes_b - componentes_a),
        "componentes_ausentes": sorted(componentes_a - componentes_b),
        "componentes_comuns": len(componentes_a & componentes_b),
        "achados_novos": sorted(achados_b - achados_a),
        "achados_ausentes": sorted(achados_a - achados_b),
        "achados_comuns": len(achados_a & achados_b),
    }
