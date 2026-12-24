"""Resumo visual das amostras já sorteadas para o estudo MGM."""
from numbers import Real

import numpy as np


def preparar_faixa_visual(amostras, limiar):
    """Entrega percentis e amostras ordenadas, sem gerar novos cenários.

    O navegador usa busca binária nos valores originais para calcular a
    proporção estritamente acima do limiar em cada ponto explorado.
    """
    valores = np.asarray(amostras, dtype=float)
    if valores.ndim != 1 or valores.size == 0 or not np.isfinite(valores).all():
        raise ValueError("Informe uma amostra unidimensional, finita e não vazia.")
    if isinstance(limiar, (bool, np.bool_)) or not isinstance(limiar, Real) or not np.isfinite(limiar):
        raise ValueError("Informe um limiar numérico finito.")
    ordenadas = np.sort(valores)
    p5, p95 = np.percentile(ordenadas, [5, 95])
    return {"p5_referencia": float(p5), "p95_referencia": float(p95),
            "amostras_ordenadas": ordenadas.tolist(), "limiar": float(limiar)}
