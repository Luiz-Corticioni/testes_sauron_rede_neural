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
        raise ValidationError("O alvo ou a cobertura declarada não permite comparação; ambos devem ter o mesmo alvo único explícito.")
    if anterior.observado_em >= atual.observado_em:
        raise ValidationError("O relatório atual deve ser posterior ao anterior.")

    def indexar(relatorio):
        return {(item["cve"], item["pacote"], item["versao"]): indice
                for indice, item in enumerate(relatorio.achados)}

    antigos, novos = indexar(anterior), indexar(atual)
    def linhas(chaves):
        return [{"cve": c, "pacote": p, "versao": v,
                 "indice_anterior": antigos.get((c, p, v)), "indice_atual": novos.get((c, p, v))}
                for c, p, v in sorted(chaves)]

    return {"adicionados": linhas(novos.keys() - antigos.keys()),
            "persistentes": linhas(novos.keys() & antigos.keys()),
            "ausentes": linhas(antigos.keys() - novos.keys())}
