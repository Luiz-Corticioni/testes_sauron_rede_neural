# Sensibilidade conjunta da perda média

Na página de sensibilidade de um cenário financeiro, informe a origem das
faixas e ao menos uma faixa para probabilidade, custo por hora ou custo
adicional. Cada faixa deve conter o valor original. Selecione **Analisar
sensibilidade conjunta**. Os botões específicos permitem baixar o JSON ou
guardar a análise com suas premissas, faixas, autor e evento de auditoria; o
histórico é incluído no backup lógico existente. O arquivo contém informações
financeiras sensíveis e não é assinado.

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

O resultado registra hashes de quatro arquivos em disco antes e depois do
cálculo, com indicação de alteração detectada ou indisponibilidade. Essas
leituras não comprovam o código carregado, integridade do ambiente ou origem
dos dados. Para análises conjuntas novas, o resultado também identifica três
objetos de código Python selecionados antes e depois do cálculo. Isso não cobre
globais, argumentos padrão, código nativo ou todas as dependências. O comando
`python manage.py verificar_ambiente_sensibilidade` compara os identificadores
registrados com o processo local. Análises anteriores a esse registro não
permitem confirmar as funções por esse método. O resultado continua sendo uma
hipótese, mesmo sem mudança detectada.

Os testes incluem casos de interação e variância zero, rejeição de faixas
inválidas, acesso e interface, além de comparação da média analítica com a
simulação Monte Carlo existente. Isso verifica a implementação sob as
hipóteses, sem validar as premissas ou a aplicabilidade a dados reais.
Em 12/12/2026, um backup cifrado de origem SQLite foi restaurado em PostgreSQL
descartável incluindo registros individuais e conjuntos. O ensaio não restaura
arquivos externos ou chaves do servidor operacional.
