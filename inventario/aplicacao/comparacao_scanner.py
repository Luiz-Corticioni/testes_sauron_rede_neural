"""Compara achados reconhecidos, sem inferir correção ou modificar incidências."""
from django.core.exceptions import ValidationError


def comparar_relatorios(anterior, atual):
    if anterior.pk == atual.pk:
        raise ValidationError("Selecione dois relatórios diferentes.")
    if (anterior.ativo_id, anterior.escopo, anterior.origem) != (atual.ativo_id, atual.escopo, atual.origem):
        raise ValidationError("Os relatórios devem ter o mesmo ativo, escopo e origem.")
    if anterior.formato != "trivy" or atual.formato != "trivy":
        raise ValidationError("A comparação exige relatórios Trivy com procedência registrada; relatórios legados não são comparáveis.")
    if not anterior.alvo_sha256 or anterior.alvo_sha256 != atual.alvo_sha256:
        raise ValidationError("Os alvos ou a cobertura declarada não permitem comparação; os grupos explícitos devem coincidir.")
    if anterior.observado_em >= atual.observado_em:
        raise ValidationError("O relatório atual deve ser posterior ao anterior.")

    def indexar(relatorio):
        indices = {(item["cve"], item["pacote"], item["versao"]): indice
                   for indice, item in enumerate(relatorio.achados)}
        grupos = relatorio.grupos_comparacao or [{"alvo_sha256": relatorio.alvo_sha256,
                  "achados": [list(chave) for chave in indices]}]
        return {(grupo["alvo_sha256"], *achado): indices[tuple(achado)]
                for grupo in grupos for achado in grupo["achados"]}

    antigos, novos = indexar(anterior), indexar(atual)
    def linhas(chaves):
        return [{"alvo_sha256": alvo, "cve": c, "pacote": p, "versao": v,
                 "indice_anterior": antigos.get((alvo, c, p, v)), "indice_atual": novos.get((alvo, c, p, v))}
                for alvo, c, p, v in sorted(chaves)]

    return {"adicionados": linhas(novos.keys() - antigos.keys()),
            "persistentes": linhas(novos.keys() & antigos.keys()),
            "ausentes": linhas(antigos.keys() - novos.keys())}
