# Evolução para hub: ensaio de base — 06/12/2026

Ensaio local do código da branch `evolução`, na base `1b859ae`, com as
alterações locais de diagnóstico do healthcheck. Não foi executado no servidor
operacional. Resultados de testes não garantem ausência de defeitos.

## Implantação e saúde

- Imagem de teste construída com o Dockerfile, reutilizando camadas em cache.
  Uma tentativa anterior com rede desativada falhou no `apk update`; não foi
  uma construção totalmente sem cache nem uma verificação de vulnerabilidades.
- Compose PostgreSQL iniciado em projeto, rede e volumes descartáveis, usando
  credenciais fictícias e a porta local 32991. Preparação concluiu com código 0,
  migrações aplicadas e conta operacional configurada.
- PostgreSQL, web e agendador ficaram `healthy`; endpoints de saúde e login
  responderam HTTP 200. O ensaio não testou login autenticado, MFA ou rede remota.
- A rotina executou em modo sem rede e terminou com estado parcial por ausência
  de cache KEV. `healthy` indica sinal de vida, não sucesso integral das rotinas.
- Contêineres locais mais antigos foram observados como `unhealthy`, com sinal
  da rotina desatualizado. A causa da interrupção da rotina não foi determinada;
  esses contêineres não foram alterados. O healthcheck passou a registrar uma
  mensagem genérica para distinguir falha do sinal e falha HTTP local.

## Backup e testes

- Sete testes de backup e revisão passaram em SQLite isolado; três testes do
  novo diagnóstico de saúde passaram.
- Dezoito testes de restauração, migração, concorrência e configuração passaram
  em PostgreSQL 16 descartável, com conta de teste capaz de criar bancos.
- O Compose de laboratório gerou backup lógico cifrado com a conta operacional.
  Esse arquivo foi restaurado em outro banco PostgreSQL descartável através de
  SQLite temporário. O comando comparou os registros e verificou a cadeia de
  auditoria. Não foram validadas âncoras externas nem restauração operacional.
- Em preparação para a fase seguinte, 37 testes de scanner, comparação, fila,
  serviços e relatório técnico passaram em PostgreSQL descartável. Eles não
  substituem o fluxo completo com relatórios reais e usuários.

O tráfego PostgreSQL desses ensaios usou `sslmode=disable` exclusivamente em
redes Docker de laboratório, sem porta do banco publicada. TLS de produção não
foi testado. Os testes usam dados sintéticos e não medem carga representativa.

## Pendente para homologação

Testar recuperação operacional, cópia externa e âncoras, chaves e arquivos,
acesso e MFA após restauração, TLS, rollback, permissões e integração no servidor
autorizado. A restauração atual é experimental, usa SQLite intermediário e não
restaura arquivos externos, chaves ou âncoras; sessões e credenciais API não são
incluídas no backup lógico. Consultar
[ensaio de restauração](ENSAIO_RESTAURACAO_POSTGRESQL.md) e
[plano de troca e retorno](PLANO_TROCA_ROLLBACK_POSTGRESQL.md).

A fase operacional seguinte requer dois relatórios Trivy reais, autorizados e
comparáveis; os testes existentes não comprovam que essa validação foi feita.
