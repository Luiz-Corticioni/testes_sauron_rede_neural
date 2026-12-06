# Exportação da análise de sensibilidade

Na página de sensibilidade de um cenário financeiro, preencha a origem
declarada das faixas, pelo menos um intervalo, a quantidade de sorteios e a
semente. O botão **Calcular e baixar JSON** executa o cálculo com os valores
atuais do formulário e envia um arquivo com:

- Premissas do cenário, incluindo origem e data de referência declaradas.
- Faixas, origem declarada para elas e resultados de cada variação individual.
- Número de amostras, semente, versões dos modelos, Python e NumPy.
- Avisos e componentes de qualidade retornados pela análise.

O arquivo pode conter informações sensíveis: proteja-o e compartilhe-o apenas
com pessoas autorizadas. Ele não é assinado, não garante integridade nem prova
que a fonte informada foi verificada. O Sauron não guarda essa exportação nem
cria histórico de execuções ao baixá-la. Conserve também a versão exata do
código e o ambiente de execução, pois o arquivo não inclui o código nem seu
hash, e uma mesma semente não garante resultados idênticos em todo ambiente.

Os valores são simulações condicionadas a hipóteses, não previsões. A análise
varia uma premissa por vez e não é uma análise global de sensibilidade. A
probabilidade informada é específica da hipótese, não o EPSS da vulnerabilidade.

## Verificação local — 06/12/2026

Os 17 testes de cenário financeiro passaram em SQLite e em PostgreSQL 16
descartável. Um teste reconstruiu o cálculo-base a partir das premissas e da
semente exportadas e conferiu as faixas recalculadas. Foram verificadas as
restrições de acesso e o cabeçalho `no-store`. A execução não validou as
premissas contra dados reais nem implantou o recurso no servidor universitário.
