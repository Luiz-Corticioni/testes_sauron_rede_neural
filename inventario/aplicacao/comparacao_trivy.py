"""Compara dois relatórios offline sem gravar ou encerrar achados."""
from inventario.dominio.observacoes import LIMITE_BYTES, extrair, json_local


def ler_relatorio(conteudo):
    if not isinstance(conteudo, bytes) or not 0 < len(conteudo) <= LIMITE_BYTES:
        raise ValueError("Cada arquivo deve ter até 2 MiB e não pode estar vazio.")
    doc = json_local(conteudo)
    itens, ignorados = extrair("trivy", conteudo)
    grupos = doc["Results"]
    if not grupos or any(not isinstance(g.get("Target"), str) or not g["Target"].strip()
                         or "Vulnerabilities" not in g
                         or any(not isinstance(g.get(campo, ""), str) or len(g.get(campo, "")) > 200
                                for campo in ("Class", "Type")) for g in grupos):
        raise ValueError("Cada relatório precisa de alvos e listas explícitas de vulnerabilidades.")
    alvos = {(g["Target"], g.get("Class", ""), g.get("Type", "")) for g in grupos}
    if len({g["Target"] for g in grupos}) != len(grupos):
        raise ValueError("Alvo repetido em múltiplos grupos; a associação ficaria ambígua.")
    achados = {tuple(i["chave"]): i["dados"] for i in itens}
    duplicados = sum(len(g["Vulnerabilities"]) for g in grupos) - len(itens) - ignorados
    return alvos, achados, ignorados, duplicados


def comparar_trivy(anterior, atual):
    alvos_a, antes, ignorados_a, duplicados_a = ler_relatorio(anterior)
    alvos_b, depois, ignorados_b, duplicados_b = ler_relatorio(atual)
    if alvos_a != alvos_b:
        raise ValueError("Alvos, classes e tipos devem coincidir entre os relatórios.")
    comuns = antes.keys() & depois.keys()
    return {
        "novos": [depois[k] for k in sorted(depois.keys() - antes.keys())],
        "ausentes": [antes[k] for k in sorted(antes.keys() - depois.keys())],
        "persistentes": [{"anterior": antes[k], "atual": depois[k]} for k in sorted(comuns)],
        "ignorados_antes": ignorados_a, "ignorados_depois": ignorados_b,
        "duplicados_antes": duplicados_a, "duplicados_depois": duplicados_b,
        "quantidade_alvos": len(alvos_a),
    }
