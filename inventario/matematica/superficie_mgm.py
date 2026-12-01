"""Resumo visual das amostras já sorteadas para o estudo MGM."""
import numpy as np


def preparar_faixa_visual(amostras, limiar):
    """Entrega percentis e amostras ordenadas, sem gerar novos cenários.

    O navegador usa busca binária nos valores originais para calcular a
    proporção estritamente acima do limiar em cada ponto explorado.
    """
    ordenadas = np.sort(np.asarray(amostras, dtype=float))
    if ordenadas.ndim != 1 or ordenadas.size == 0 or not np.isfinite(ordenadas).all():
        raise ValueError("Informe uma amostra unidimensional, finita e não vazia.")
    p5, p95 = np.percentile(ordenadas, [5, 95])
    return {"p5_referencia": float(p5), "p95_referencia": float(p95),
            "amostras_ordenadas": ordenadas.tolist(), "limiar": float(limiar)}
