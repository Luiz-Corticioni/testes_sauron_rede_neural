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
compõem a mesma intervenção hipotética e os gráficos existentes comparam o
cenário atual ao resultado após as correções, com as mesmas amostras. Isso não
calcula múltiplas alternativas independentes lado a lado.

A lista de incidências mostra até 500 vínculos elegíveis, em ordem do inventário;
IDs adicionais podem ser informados no laboratório. A busca cobre somente as
opções exibidas. Os dados vêm do inventário autorizado e não são enviados para
serviços externos pela busca. O cálculo mantém suas permissões, requisitos de
EPSS, limites e premissas. Seleção não altera incidências, nem prova exploração,
correção ou perda real. Custos e fatores continuam sendo hipóteses.

## Pendências identificadas e ordem proposta

1. **Comparação de alternativas:** cenários A/B independentes com mesma base,
   semente, horizonte, custos e seleção explícita de referências; bloquear ou
   sinalizar parâmetros incompatíveis. Preservar incerteza e não somar ganhos
   marginais. Precisam de desenho, implementação e testes.
2. **Busca escalável:** busca paginada no servidor com autorização, limites e
   preservação de seleção para inventários maiores que a lista local. Falta
   testar carga e comportamento sob alteração concorrente do inventário.
3. **Reprodutibilidade financeira:** identificar versão efetiva do código e
   ambiente junto com premissas, sem afirmar que uma semente garante igualdade
   entre plataformas. A exportação registra hashes de alguns arquivos em disco,
   mas não comprova o código carregado nem identifica todo o ambiente.
4. **Dados e modelos:** backtest com históricos verificáveis, revisão independente
   das premissas, calibração financeira e análise global de sensibilidade. Não
   há base suficiente para declarar esses modelos validados.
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
