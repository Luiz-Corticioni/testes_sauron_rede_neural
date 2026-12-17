# Painel de confiabilidade das fontes

O painel aparece em **Estado das fontes**, na **Fila de decisões** e na ficha
de **Serviço de negócio**, para usuários com as permissões correspondentes. É
uma leitura local: não consulta a internet, não altera a fila, os registros ou
as fontes, e não testa a conexão atual com os provedores.

## O que o painel mostra

- **KEV:** estado e data do catálogo em cache. Catálogo vazio, cache ausente,
  inválido e desatualizado são apresentados conforme o diagnóstico existente.
- **NVD:** contagens da amostra de CVEs do inventário, limitada a 100 CVEs e
  4 MiB de leitura. A tela identifica amostras parciais e dados não lidos; ela
  não afirma que a amostra representa todas as CVEs. Uma resposta recebida não
  comprova que o cache foi validado ou gravado.
- **EPSS global:** contagens de CVEs com observação coerente recente, antiga,
  futura ou ausente/incoerente. A janela local considera a data atual UTC e os
  dois dias anteriores. Coerência exige que CVE, data e valor correspondam à
  observação vinculada.
- **EPSS do recorte:** na fila, considera CVEs distintas das incidências que
  correspondem aos filtros, em todas as páginas. No serviço, considera CVEs
  distintas de todas as incidências dos ativos do perímetro, inclusive as
  encerradas. Incidências sem CVE não entram no denominador. A fila exige a
  mesma coerência e janela para usar EPSS na ordenação; o painel usa CVEs
  distintas como denominador e a fila ordena incidências, por isso suas contagens
  e posições não são diretamente comparáveis. O painel não altera a regra.
- **Scanner do recorte:** total de relatórios, número de ativos que possuem ao
  menos um relatório e datas mais recentes. Na fila, o recorte segue os filtros;
  no serviço, os ativos do perímetro. A tentativa de importação exibida é
  global: não há associação da tentativa com o recorte. O painel não define
  prazo universal de validade nem comprova cobertura ou correção; uma data de
  observação futura é destacada para revisão.
- **Wazuh:** quantidade de observações Wazuh ainda visíveis pela política de
  retenção, data mais recente e estado de habilitação da importação. O dado é
  global e offline: não implica associação aos ativos do recorte, detecção
  contínua, conectividade ou comprometimento.

A última tentativa registrada é apresentada separadamente dos dados locais:
uma falha pode coexistir com cache anterior. Ausência de dados ou de histórico
de tentativa não significa que uma fonte está fora do ar nem que o ambiente está
seguro. Os limites e estados apresentados não validam a aplicabilidade das CVEs.

## Permissões e limites

O diagnóstico global requer leitura de vulnerabilidades. A fila exige também
leitura de ativos e incidências. A ficha do serviço só mostra o painel quando há
leitura de incidências e vulnerabilidades, além das permissões da própria ficha.
Contagens de scanner exigem as permissões de leitura de documentos; dados de
Wazuh exigem leitura de observações e suas revisões. A tela e as páginas que
incluem o painel usam `Cache-Control: no-store`.

Os dados de cada seção são calculados no momento da requisição e podem mudar
entre consultas. O indicador não é um índice de segurança nem substitui
verificação humana, testes de cobertura do scanner ou homologação em produção.

Registros locais ou respostas JSON com aninhamento excessivo são tratados como
inválidos; a ausência de um registro confiável não comprova falha da fonte.
## Validação de respostas externas

O transporte de CISA, NVD e FIRST rejeita JSON com chaves repetidas ou
constantes não finitas explícitas, assim como valores que excedem a
representação finita do processo. Uma falha de atualização KEV não substitui o
cache anterior; confira sua idade e o estado da consulta antes de usá-lo. A
validação de formato não autentica o conteúdo nem garante dados completos.
