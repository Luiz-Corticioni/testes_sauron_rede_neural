# Ensaio de permissões PostgreSQL — 01/12/2026

Em um laboratório Docker isolado, com banco e credenciais fictícios, o Compose
foi alterado para usar `DATABASE_ADMIN_URL` apenas na preparação e `DATABASE_URL`
com a role `sauron_app` na aplicação e no agendador. As variáveis administrativas
conhecidas são sobrescritas nesses serviços; o `.env` continua sensível e não
deve ser montado ou disponibilizado a eles por outro meio.

A preparação executa as migrações como administrador e, em seguida, cria ou
atualiza a conta operacional. Concede acesso de leitura e escrita às tabelas
de aplicação e sequências, mas somente leitura e inserção na auditoria e somente
leitura no histórico de migrações. A role não recebe permissão de criar objetos
no schema público, criar bancos, criar roles ou usar privilégios de superusuário.
A preparação recusa uma role com privilégios administrativos, associações ou
objetos próprios, e verifica se permissões herdadas contrariam as restrições de
auditoria e do histórico de migrações. O schema `public` deve pertencer ao banco
dedicado do Sauron: o provisionamento revoga `CREATE` de `PUBLIC` nesse schema.

## Verificações realizadas

* Uma instalação nova iniciou com as duas contas; preparação repetida e
  recriação dos contêineres também funcionaram. A Aurora fictícia e a auditoria
  foram criadas com a conta operacional; o backup lógico também foi executado.
* A conta operacional não era superusuária nem podia criar banco ou roles.
  Tentativas reais de alterar, apagar ou truncar auditoria, criar tabela e
  apagar histórico de migrações foram negadas. O catálogo também confirmou a
  ausência de INSERT, UPDATE, DELETE e TRUNCATE no histórico de migrações.
* Após concessão temporária de `CREATEDB` à role do laboratório, a preparação
  recusou configurá-la; o privilégio foi removido ao final do teste.
* A aplicação e o agendador foram verificados sem os valores de
  `DATABASE_ADMIN_URL` e `POSTGRES_PASSWORD` no ambiente. A rota de saúde
  respondeu HTTP 200.
* Doze testes de configuração e concorrência passaram em PostgreSQL, em banco
  de testes separado; seis testes dirigidos passaram também em SQLite. Os testes
  Django PostgreSQL usaram a conta administrativa para criar e limpar o banco de
  testes; as operações com a conta restrita foram verificadas no laboratório.

Os grants ainda são amplos para tabelas operacionais e devem ser refinados por
função antes de uma política de menor privilégio mais estrita. A URL de laboratório
usa `sslmode=disable`: TLS, certificados, rede real, gerenciamento de segredos e
continuidade após mudanças no servidor não foram homologados. A carga do SQLite
para PostgreSQL e a restauração diretamente para PostgreSQL permanecem pendentes.
