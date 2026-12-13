# Comparador de risco: pesquisa e pendências

## Pesquisa — 11/12/2026

O [comparador público da Mais Retorno](https://maisretorno.com/comparacao-fundos/%5Bperiod%5D/%5Bbenchmarks%5D/comparacao-fundos)
apresenta busca por nome ou CNPJ, seleção de ativos, gráficos, indicadores e
períodos. Sua [documentação do comparador PRO](https://maisretorno.crisp.help/pt/article/comparador-no-pro-1ypp9ew/)
descreve comparação por nome ou código, indicadores, referências de mercado e
exportação. Ela distingue séries exibidas dos benchmarks usados nos cálculos;
essa distinção é relevante para não atribuir ao gráfico uma referência que não
faz parte do modelo. A pesquisa consultou páginas públicas, não o código-fonte
ou uma sessão autenticada. Aqui, gráfico significa visualização de séries; não
há evidência nessas páginas de que a busca use uma estrutura de dados em grafo.

Para o Alethion, a ideia adaptada é buscar e selecionar elementos do próprio
inventário, comparar hipóteses com a mesma base e explicitar escopo, dados,
período e método. **Não** se transferem métricas financeiras como Sharpe,
correlação ou rentabilidade histórica para perdas simuladas sem definição e
dados apropriados. Não há comparação multiempresa isolada nem dados históricos
de empresas reais no recurso entregue.

## Primeira entrega

No simulador de inventário, a busca filtra CVEs e incidências exibidas por ID ou
nome do ativo. Ela não desmarca opções ocultas; o contador informa quantas
permanecem selecionadas. A seleção de uma CVE representa todos os vínculos
elegíveis daquela CVE; a seleção individual aplica-se a uma incidência. Ambas
compõem uma intervenção hipotética e os gráficos existentes comparam o
cenário atual ao resultado após as correções. O painel A/B permite capturar duas
combinações independentes, exibir estatísticas e comparar curvas de excedência.
As fotografias capturadas ficam na memória da página até serem guardadas ou a
página ser recarregada. Dados ou parâmetros alterados não as atualizam automaticamente.
Usuários com permissão de alterar incidências podem guardar a comparação: o
servidor recalcula as duas alternativas e verifica a assinatura e a versão do
inventário antes de gravar um resumo auditado. A página oferece download dos
dez registros recentes a quem tem as permissões de leitura de risco. O JSON
inclui parâmetros e valores financeiros sensíveis. A gravação integra o backup
lógico, mas não garante imutabilidade nem autenticação externa; alterações
diretas no banco podem escapar aos mecanismos usuais de controle de versão.
O botão **Abrir gráfico** recupera uma comparação histórica sem alterar o
formulário nem recalcular. Ela é identificada como histórica e pode estar
desatualizada; ao capturar uma nova opção, ambas as opções históricas são
substituídas para evitar misturar resultados. O modo demonstrativo é destacado.
Se a resposta da gravação falhar, a interface trata o resultado como incerto e
orienta conferir o histórico antes de refazer; não há repetição automática.
A página e as respostas da API de cálculo orientam navegadores e proxies a
não armazenar seu conteúdo em cache; isso não apaga cópias já existentes.
Em 12/12/2026 um ensaio PostgreSQL→PostgreSQL descartável restaurou também um
registro sintético de comparação e seu autor; não é uma restauração operacional.

O servidor fornece uma assinatura das entradas efetivas, parâmetros comuns,
data UTC e versão declarada do modelo; a página também exige mesma versão de
dados, distribuição de referência e pontos da curva. Opções incompatíveis são
ocultadas até serem capturadas novamente. A assinatura não autentica o servidor
nem comprova que o código e o ambiente carregados permaneceram idênticos entre
requisições. Com a mesma implementação, entradas e semente, o modelo existente
usa sorteios comuns; não se trata de histórico real nem de intervalo de confiança.
O código de cálculo, os dados cadastrados e os custos dos controles não mudam.

A lista de incidências mostra até 500 vínculos elegíveis, em ordem do inventário;
IDs adicionais podem ser informados no laboratório. A busca cobre somente as
opções exibidas. A busca adicional no servidor consulta todos os vínculos
elegíveis por ID, CVE, nome ou hostname do ativo, em páginas de até 25 itens.
Ela mantém os IDs escolhidos no campo do laboratório entre páginas, não grava
cadastros e exige as mesmas permissões do simulador. A página seguinte usa o ID
como cursor: alterações concorrentes podem mudar o conjunto e exigem nova busca.
O cálculo revalida os IDs, que podem deixar de ser elegíveis. A consulta usa
busca textual no banco; desempenho para grandes bases ainda precisa de medição.
Os dados vêm do inventário autorizado e não são enviados para serviços externos
pela busca. O cálculo mantém suas permissões, requisitos de
EPSS, limites e premissas. Seleção não altera incidências, nem prova exploração,
correção ou perda real. Custos e fatores continuam sendo hipóteses.

## Pendências identificadas e ordem proposta

1. **Comparação de alternativas:** A/B usa referência comum, recusa bases
   incompatíveis e permite guardar um resumo recalculado. Permanecem dados reais
   autorizados, autenticação do ambiente executado e avaliação humana da
   interpretação; não some ganhos marginais.
2. **Busca paginada:** busca no servidor e preservação dos IDs estão disponíveis.
   Uma [medição local sintética](BENCHMARK_BUSCA_MONTECARLO.md) cobre até 50 mil
   incidências; uma inspeção local dos planos motivou reduzir as colunas lidas.
   Faltam carga real, avaliação de índices e alterações concorrentes com
   usuários; a paginação não é um snapshot transacional.
3. **Reprodutibilidade financeira:** a sensibilidade registra versões do processo
   e hashes de alguns arquivos e funções carregadas antes e depois do cálculo,
   indicando alteração detectada ou indisponibilidade. Ainda faltam identidade
   verificável de toda a imagem e preservação do ambiente; os hashes locais não
   autenticam esses pontos, nem uma semente garante igualdade entre plataformas.
4. **Dados e modelos:** um [experimento público EPSS/KEV](AVALIACAO_PUBLICA_EPSS_KEV.md)
   usa dados históricos fixados, mas não avalia a fila do Alethion. Permanecem
   backtest da fila com histórico adequado, revisão independente das premissas
   e calibração financeira. O [protocolo da fila atual](PROTOCOLO_BACKTEST_FILA_ATUAL.md)
   especifica os dados necessários e o executor offline atual; faltam avaliação
   independente, equivalência mais ampla entre bancos e histórico autorizado.
   A [sensibilidade conjunta analítica](SENSIBILIDADE_GLOBAL_FINANCEIRA.md)
   cobre três premissas sob hipóteses restritas; não há base para declarar os
   modelos validados.
5. **Integrações:** homologar arquivos e conectores externos, rastrear falhas e
   não repetir automaticamente envios de resultado incerto.
6. **Operação:** ensaiar restauração completa, cópias externas, TLS, carga,
   permissões e rollback em ambiente autorizado. Ensaios locais não equivalem
   à implantação de produção.
7. **Multiempresa e isolamento:** delimitar identidade, acesso e escopo antes
   de comparar organizações. O banco atual é compartilhado e não oferece
   isolamento multi-inquilino comprovado.
8. **Experiência e validação:** avaliar acessibilidade e interpretação com
   pessoas reais. A avaliação com usuários e a homologação do servidor
   universitário foram adiadas pelo solicitante; não estão concluídas.

Esta lista organiza as pendências encontradas no [roadmap](ROADMAP_ATUAL.md) e
no [plano do hub](PLANO_ABSORCAO_HUB.md); não garante identificar todas as falhas
possíveis. Cada item requer critérios próprios, dados e verificação adequados.
