# Sensibilidade conjunta da perda média

Na página de sensibilidade de um cenário financeiro, informe a origem das
faixas e ao menos uma faixa para probabilidade, custo por hora ou custo
adicional. Cada faixa deve conter o valor original. Selecione **Analisar
sensibilidade conjunta**. A saída é temporária; os botões de guardar e baixar
referem-se à análise individual existente.

As faixas fornecidas são tratadas como distribuições uniformes **independentes**;
premissas sem faixa ficam fixas. Isso é uma hipótese de análise, não uma
afirmação sobre a distribuição verdadeira. A duração PERT declarada e o início
uniforme de interrupção continuam fixos como distribuições do modelo. Não se
modelam correlações entre premissas, custo de controle, cenário após controle ou
perda secundária. Os índices se referem à variabilidade da perda **média por
combinação de premissas**, não a P95 ou à variação de perdas entre incidentes.

O índice de primeira ordem mede a parcela da variância explicada pelo fator
isolado, sob essas hipóteses. O total inclui suas interações com outros fatores;
índices totais não devem ser somados. Se a perda média não variar nas faixas,
os índices são exibidos como indisponíveis. Não representam causalidade,
calibração empírica, risco real nem prioridade automática de investimento.

## Derivação

No modelo individual existente, com início uniforme em 720 horas e duração
PERT `D` entre zero e 720, a duração contabilizada tem esperança
`H = E[D] - E[D²]/1440`. Os dois momentos de `D` são obtidos pela beta-PERT
com parâmetro quatro usado no simulador. Para probabilidade `P`, custo horário
`C` e custo adicional `A`, a perda média por combinação é `Y = P × (H × C + A)`.

Para variáveis independentes, escreva `Q = H × C + A`. Então
`Var(Y) = Var(P) × E[Q]² + E[P²] × Var(Q)`, com
`Var(Q) = H² × Var(C) + Var(A)`. Médias e variâncias de cada uniforme são
calculadas diretamente a partir dos extremos. A decomposição de Sobol é
analítica e inclui as interações de `P` com os dois custos; ela não requer
sorteios nem usa os campos de quantidade e semente do formulário. Alterações
futuras da distribuição de duração, do horizonte ou da fórmula principal
exigem revisão e versionamento desta derivação.

Os testes incluem casos de interação e variância zero, rejeição de faixas
inválidas, acesso e interface, além de comparação da média analítica com a
simulação Monte Carlo existente. Isso verifica a implementação sob as
hipóteses, sem validar as premissas ou a aplicabilidade a dados reais.
