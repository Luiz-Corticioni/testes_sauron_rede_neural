"""Índices analíticos de Sobol para a perda média do modelo de interrupção."""


def decompor_media(cenario, faixas):
    """Entradas uniformes independentes; durações PERT e início uniforme fixos."""
    minimo, moda, maximo = (float(cenario.horas_min), float(cenario.horas_moda), float(cenario.horas_max))
    amplitude = maximo - minimo
    alfa = 1 + 4 * (moda - minimo) / amplitude
    beta = 1 + 4 * (maximo - moda) / amplitude
    media_beta = alfa / (alfa + beta)
    segundo_beta = alfa * (alfa + 1) / ((alfa + beta) * (alfa + beta + 1))
    media_duracao = minimo + amplitude * media_beta
    segundo_momento = minimo**2 + 2 * minimo * amplitude * media_beta + amplitude**2 * segundo_beta
    horas_esperadas = media_duracao - segundo_momento / 1440

    medias, variancias = {}, {}
    for campo in ('probabilidade', 'custo_hora', 'custo_adicional'):
        baixo, alto = faixas.get(campo, (float(getattr(cenario, campo)),) * 2)
        medias[campo] = (baixo + alto) / 2
        variancias[campo] = (alto - baixo)**2 / 12
    p, c, a = (medias[k] for k in ('probabilidade', 'custo_hora', 'custo_adicional'))
    vp, vc, va = (variancias[k] for k in ('probabilidade', 'custo_hora', 'custo_adicional'))
    media_custo = horas_esperadas * c + a
    variancia_custo_hora = horas_esperadas**2 * vc
    variancia_custo = variancia_custo_hora + va
    variancia = vp * media_custo**2 + (vp + p**2) * variancia_custo
    primeiro = (vp * media_custo**2, p**2 * variancia_custo_hora, p**2 * va)
    total = (vp * (media_custo**2 + variancia_custo), (vp + p**2) * variancia_custo_hora,
             (vp + p**2) * va)
    fatores = [{'campo': campo, 'primeira_ordem': primeiro[i] / variancia if variancia else None,
                'total': total[i] / variancia if variancia else None}
               for i, campo in enumerate(('probabilidade', 'custo_hora', 'custo_adicional'))]
    return {'horas_esperadas': horas_esperadas, 'media_perdas_medias': p * media_custo,
            'variancia_perdas_medias': variancia, 'fatores': fatores}
