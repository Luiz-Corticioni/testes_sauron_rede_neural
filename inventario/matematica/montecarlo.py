"""Cenários hipotéticos de perda em 30 dias; não é uma implementação FAIR completa.
EPSS não é probabilidade de comprometimento do ativo. Custos, fatores de cenário,
independência entre vínculos e máximo por ativo exigem validação no ambiente.
Não anualiza EPSS, não interpola dias e não inventa EPSS a partir de CVSS.
"""
from collections import defaultdict
from collections.abc import Mapping
import hashlib
import math
import numpy as np

CUSTOS_CLIENTE = {"C": (200_000, 1_500_000, 12_000_000),
                  "I": (30_000, 250_000, 2_000_000), "A": (50_000, 400_000, 3_000_000)}
PESO_CIA = {"N": 0., "L": .3, "H": 1.}


def numero(valor, nome, minimo=0., maximo=1e15):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor) or not minimo <= valor <= maximo:
        raise ValueError(f"{nome}: informe número finito entre {minimo:g} e {maximo:g}.")
    return float(valor)


def validar_custos(custos):
    if not isinstance(custos, dict) or set(custos) != {"C", "I", "A"}:
        raise ValueError("Informe custos para C, I e A.")
    saida = {}
    for dim, custo in custos.items():
        if isinstance(custo, (list, tuple)):
            if len(custo) != 3:
                raise ValueError(f"Custo {dim}: PERT exige mínimo, moda e máximo.")
            a, m, b = [numero(v, f"Custo {dim}") for v in custo]
            if not a < m < b:
                raise ValueError(f"Custo {dim}: PERT exige mínimo < moda < máximo.")
            saida[dim] = (a, m, b)
        else:
            saida[dim] = numero(custo, f"Custo fixo {dim}")
    return saida


def pert(minimo, moda, maximo, size, rng, lamb=4):
    """A mesma distribuição beta-PERT do protótipo, com RNG explícito."""
    minimo, moda, maximo = validar_custos({d: (minimo, moda, maximo) for d in "CIA"})["C"]
    numero(lamb, "Parâmetro PERT", 0.000001, 100)
    a = 1 + lamb * (moda - minimo) / (maximo - minimo)
    b = 1 + lamb * (maximo - moda) / (maximo - minimo)
    return minimo + rng.beta(a, b, size) * (maximo - minimo)


def parse_vetor(vetor, cvss):
    """CVSS 3.x; vetor ausente/versão não suportada usa impacto estimado CVSS/10."""
    if not isinstance(vetor, str):
        raise ValueError("O vetor CVSS deve ser texto.")
    if not vetor.startswith(("CVSS:3.0/", "CVSS:3.1/")):
        return {d: cvss / 10 for d in "CIA"}, True
    try:
        partes = [p.split(":") for p in vetor.split("/")[1:]]
        if any(len(p) != 2 for p in partes) or len(dict(partes)) != len(partes):
            raise ValueError
        cia = dict(partes)
        return {d: PESO_CIA[cia[d]] for d in "CIA"}, False
    except (KeyError, ValueError) as erro:
        raise ValueError("Vetor CVSS 3 inválido: informe C/I/A com N, L ou H.") from erro


def prob_30dias(v):
    numero(v.get("cvss"), "CVSS", 0, 10)
    if v.get("epss") is None:
        raise ValueError("Sem EPSS: não é possível atribuir uma probabilidade ao cenário.")
    epss = numero(v["epss"], "EPSS", 0, 1)
    if type(v.get("kev", False)) is not bool:
        raise ValueError("KEV deve ser verdadeiro ou falso.")
    fator = numero(v.get("exposicao", 1.), "Fator de cenário", 0, 1)
    return epss*fator, epss


def resumo(x):
    pontos = np.percentile(x, [5, 50, 90, 95, 99])
    return {"media": float(x.mean()), **{f"P{p}": float(v) for p, v in zip((5, 50, 90, 95, 99), pontos)},
            "probabilidade_perda": float((x > 0).mean())}


def simular(vulns, custos=None, n=20_000, seed=42, teto=None, corrigidas=None,
            probabilidades=None, uniformes=None, limite_excedencia=None, incluir_visual=False):
    """Um evento por vínculo/30 dias; maior perda por ativo e soma entre ativos.
    Amostras comuns mantêm a comparação reprodutível. Ganhos marginais não somam.
    """
    if type(n) is not int or not 1 <= n <= 100_000:
        raise ValueError("Número de simulações deve ser inteiro de 1 a 100000.")
    if type(seed) is not int or not 0 <= seed <= 2**32-1:
        raise ValueError("Seed deve ser inteiro de 0 a 4294967295.")
    custos = validar_custos(CUSTOS_CLIENTE if custos is None else custos)
    teto = numero(teto, "Teto para 30 dias") if teto is not None else None
    limite_excedencia = numero(limite_excedencia, "Limite de apetite") if limite_excedencia is not None else None
    if not isinstance(vulns, (list, tuple)):
        raise ValueError("Entradas e correções devem ser listas.")
    if probabilidades is not None and not isinstance(probabilidades, Mapping):
        raise ValueError("Probabilidades devem ser um mapa por incidência.")
    if uniformes is not None and not isinstance(uniformes, Mapping):
        raise ValueError("Sorteios correlacionados devem ser um mapa por incidência.")
    corrigidas = [] if corrigidas is None else corrigidas
    if not isinstance(corrigidas, (list, tuple)) or any(not isinstance(c, str) for c in corrigidas):
        raise ValueError("Correções exigem identificadores de texto.")
    grupos, vistos, metadados = defaultdict(list), set(), []
    for v in vulns:
        if not isinstance(v, dict) or any(not isinstance(v.get(k), str) or not v[k].strip() for k in ("ativo", "cve")):
            raise ValueError("Cada entrada exige ativo e CVE/ID.")
        if "id" in v and (not isinstance(v["id"], str) or not v["id"].strip()):
            raise ValueError("ID da incidência deve ser texto não vazio.")
        chave = (v["ativo"], v["cve"])
        if chave in vistos:
            raise ValueError("Vínculo ativo/CVE duplicado.")
        vistos.add(chave)
        if probabilidades is None:
            prob, epss = prob_30dias(v)
        else:
            numero(v.get("cvss"), "CVSS", 0, 10)
            if type(v.get("kev", False)) is not bool:
                raise ValueError("KEV deve ser verdadeiro ou falso.")
            epss = None if v.get("epss") is None else numero(v["epss"], "EPSS", 0, 1)
        chave_entrada = v.get("id", v["cve"])
        if probabilidades is not None:
            if chave_entrada not in probabilidades:
                raise ValueError("Falta probabilidade de cenário para uma incidência.")
            prob = np.asarray(probabilidades[chave_entrada], dtype=float)
            if prob.shape not in ((), (n,)) or not np.all(np.isfinite(prob)) or np.any((prob < 0) | (prob > 1)):
                raise ValueError("Probabilidade de cenário inválida.")
        cia, estimado = parse_vetor(v.get("vetor", ""), float(v["cvss"]))
        grupos[v["ativo"]].append((v, prob, cia))
        metadados.append({"ativo": v["ativo"], "cve": v["cve"], "epss": epss,
            "origem_epss": "informado" if epss is not None else "indisponível", "epss_data": v.get("epss_data"), "impacto_estimado": estimado,
            "probabilidade_cenario_30d": float(np.mean(prob)), "kev": v.get("kev", False),
            "observacao_epss_id": v.get("observacao_epss_id"), "epss_fonte": v.get("epss_fonte"),
            "epss_situacao": v.get("epss_situacao", "Não informada")})
    ids = sorted({v["cve"] for v in vulns})
    if set(corrigidas) - (set(ids) | {v.get("id", v["cve"]) for v in vulns}):
        raise ValueError("Correção contém CVE/ID sem incidência elegível.")
    retiradas = set(corrigidas)
    total, depois = np.zeros(n), np.zeros(n)
    atribuicoes = {c: np.zeros(n) for c in ids}
    reducoes = {c: np.zeros(n) for c in ids}
    for ativo in sorted(grupos):
        maior, segundo, vencedor, apos = np.zeros(n), np.zeros(n), np.full(n, -1, dtype=int), np.zeros(n)
        entradas = sorted(grupos[ativo], key=lambda item: item[0]["cve"])
        for indice, (v, prob, cia) in enumerate(entradas):
            chave = hashlib.sha256(f"{seed}|{ativo}|{v['cve']}".encode()).digest()
            rng = np.random.default_rng(int.from_bytes(chave[:16], "big"))
            sorteios = rng.random(n)
            if uniformes is not None:
                if v.get("id", v["cve"]) not in uniformes:
                    raise ValueError("Faltam sorteios correlacionados para uma incidência.")
                sorteios = np.asarray(uniformes[v.get("id", v["cve"])], dtype=float)
                if sorteios.shape != (n,) or not np.all(np.isfinite(sorteios)) or np.any((sorteios < 0) | (sorteios > 1)):
                    raise ValueError("Sorteios correlacionados inválidos.")
            ocorre, custo = sorteios < prob, np.zeros(n)
            for dim in "CIA":
                c = custos[dim]
                custo += cia[dim] * (pert(*c, n, rng) if isinstance(c, tuple) else c)
            perda = ocorre*custo
            if v["cve"] not in retiradas and v.get("id") not in retiradas:
                np.maximum(apos, perda, out=apos)
            troca = perda > maior
            segundo = np.where(troca, maior, np.maximum(segundo, perda))
            maior = np.maximum(maior, perda)
            vencedor[troca] = indice
        total += maior
        depois += apos
        for indice, (v, _, _) in enumerate(entradas):
            mascara = vencedor == indice
            atribuicoes[v["cve"]] += np.where(mascara, maior, 0)
            reducoes[v["cve"]] += np.where(mascara, maior-segundo, 0)
    bruto = total.copy()
    if teto is not None:
        np.minimum(total, teto, out=total)
        np.minimum(depois, teto, out=depois)
    fator = np.divide(total, bruto, out=np.zeros(n), where=bruto > 0)
    contribuicao = [{"cve": c, "media_atribuida": float((atribuicoes[c]*fator).mean()),
        "ganho_correcao": float((total-(np.minimum(bruto-reducoes[c], teto) if teto is not None else bruto-reducoes[c])).mean())} for c in ids]
    limites = np.unique(np.r_[0., np.percentile(total, np.linspace(0, 100, 41))])
    # Faixas comuns permitem comparar os mesmos limites sem transmitir as amostras.
    maximo = float(max(total.max(), depois.max()))
    bordas = np.linspace(0, maximo if maximo > 0 else 1., 25)
    contagem, _ = np.histogram(total, bins=bordas)
    contagem_depois, _ = np.histogram(depois, bins=bordas)
    resultado = {"versao_modelo": "sauron.montecarlo/30d-v1", "horizonte_dias": 30, "disponivel": True,
        "n": n, "seed": seed, "antes": resumo(total), "depois": resumo(depois),
        "ganho_media": float((total-depois).mean()),
        "histograma": [{"minimo": float(bordas[i]), "maximo": float(bordas[i+1]),
                        "atual": int(contagem[i]), "depois": int(contagem_depois[i])} for i in range(24)],
        "excedencia": [{"perda": float(x), "probabilidade": float((total > x).mean()),
                        "probabilidade_depois": float((depois > x).mean())} for x in limites],
        "contribuicoes": contribuicao, "entradas": metadados,
        "aviso": "Estimativa, não previsão. Cenário hipotético de 30 dias; custos e fatores não calibrados. Não estima a chance de comprometimento de um ativo e não implementa FAIR completo."}
    if incluir_visual:
        from inventario.matematica.superficie_mgm import preparar_faixa_visual
        amostras = depois / 1_000_000
        media = float(amostras.mean())
        p95 = float(np.percentile(amostras, 95))
        dias = list(range(0, 31, 2))
        reducoes = list(range(0, 101, 10))
        superficie = {"dias": dias, "reducoes": reducoes, "fixo": 0, "dias_base": 30,
                      "moeda": "R$", "media_referencia": media, "p95_referencia": p95,
                      "selecionado": {"dias": 30, "reducao": 0},
                      "valores": [[media * d / 30 * (1-r/100) for d in dias] for r in reducoes],
                      "p95": [[p95 * d / 30 * (1-r/100) for d in dias] for r in reducoes]}
        superficie.update(preparar_faixa_visual(amostras, p95))
        resultado["superficie_visual"] = superficie
    if limite_excedencia is not None:
        resultado["probabilidade_acima_limite"] = float((total > limite_excedencia).mean())
    return resultado
