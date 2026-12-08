# PostgreSQL: preparação e ensaios de migração

> **Estado atual:** para escolher o banco, produzir backup e entender os limites
> da recuperação, comece pela [referência de banco e recuperação](BANCO_BACKUP_RECUPERACAO.md).
> Este documento conserva o procedimento inicial e evidências de diferentes datas;
> ensaios históricos não homologam a migração no servidor real.

Esta etapa disponibiliza uma instalação PostgreSQL separada, construída com a
imagem do próprio Sauron. A aplicação continua usando SQLite por padrão; mudar
`DATABASE_URL` não transfere os dados existentes. O PostgreSQL começa vazio e
as migrações Django criam seu esquema. Não aponte uma instalação em uso para
esse banco esperando encontrar os dados antigos.

## Ensaio isolado

Use uma cópia de trabalho e um `.env` privado. Execute
`python scripts/preparar_ambiente.py` apenas se ainda não existir um `.env`;
o comando não sobrescreve um arquivo existente. Acrescente ou edite nele:

```dotenv
POSTGRES_PASSWORD=SUBSTITUA_POR_SENHA_FORTE
DATABASE_ADMIN_URL=postgresql://sauron:SUBSTITUA_POR_SENHA_FORTE@postgres:5432/sauron?sslmode=disable
DATABASE_URL=postgresql://sauron_app:OUTRA_SENHA_FORTE@postgres:5432/sauron?sslmode=disable
SAURON_POSTGRES_PORT=2229
SAURON_CSRF_TRUSTED_ORIGINS=http://127.0.0.1:2229,http://localhost:2229
```

`POSTGRES_PASSWORD` deve corresponder à senha da URL administrativa; use uma
senha diferente para `sauron_app`. Caracteres especiais na senha dentro da URL devem
ser codificados em percent-encoding. Não publique o `.env`, a URL ou a saída de
`docker compose config`, pois contêm credenciais. O exemplo sem TLS serve somente
para teste em host e rede Docker privados e confiáveis; para produção configure
TLS no servidor PostgreSQL, certificados confiáveis e `sslmode=verify-full`.

Com Docker ativo, na pasta do projeto:

```sh
docker compose -p sauron-pg-lab -f compose.postgres.yaml config --quiet
docker compose -p sauron-pg-lab -f compose.postgres.yaml up -d --build
docker compose -p sauron-pg-lab -f compose.postgres.yaml ps -a
docker compose -p sauron-pg-lab -f compose.postgres.yaml logs --tail=100 preparar sauron agendador
```

A aplicação fica em `http://127.0.0.1:2229/`; preserve eventuais origens existentes
ao acrescentar as novas e ajuste `SAURON_ALLOWED_HOSTS` e
`SAURON_CSRF_TRUSTED_ORIGINS` para o endereço usado. O PostgreSQL não
publica porta no host. O projeto Compose separado cria volumes próprios para o
banco e os arquivos; não copia o volume anterior. Preparação usa a URL
administrativa; web e agendador usam `DATABASE_URL` e não recebem as variáveis
administrativas conhecidas do Compose. Para usuários novos, use os comandos de
cadastro e MFA do guia Docker. Preserve as chaves originais de auditoria e backup
ao ensaiar uma futura migração de dados: chaves novas não validam dados antigos.

Antes de reconfigurar uma instalação real, identifique o banco SQLite e os
volumes, interrompa escritas em uma janela controlada, faça backup cifrado e
ensaie sua restauração. A cópia lógica atual omite sessões e algumas credenciais
e contadores operacionais; a restauração legada cria SQLite. O
[ensaio atual de restauração em PostgreSQL](ENSAIO_RESTAURACAO_POSTGRESQL.md)
usa diretamente um banco descartável, sem SQLite intermediário, e não foi
homologado para recuperação em produção. Existe também um
[ensaio de carga restrito a banco descartável](ENSAIO_TRANSFERENCIA_SQLITE_POSTGRESQL.md),
mas ainda é preciso homologar uma carga operacional, incluindo fluxos de login,
MFA, cenários e arquivos. Somente após testes de integridade, rollback e backup
de PostgreSQL deve ocorrer a mudança definitiva. Não apague o SQLite ou volumes
antigos durante o ensaio.

O Compose e o driver foram preparados nesta etapa; a validação em servidor
PostgreSQL real deve ser registrada para cada ambiente antes de uso operacional.

## Conferência da origem SQLite

Os resultados dos ensaios funcionais com dados migrados e restaurados estão em
[VALIDACAO_FUNCIONAL_MIGRACAO_POSTGRESQL.md](VALIDACAO_FUNCIONAL_MIGRACAO_POSTGRESQL.md).
O [plano de troca e retorno](PLANO_TROCA_ROLLBACK_POSTGRESQL.md) reúne os
pré-requisitos pendentes para o servidor e os resultados finais de laboratório.

O comando abaixo abre o arquivo existente em modo somente leitura e apresenta
contagens por tabela, última migração de inventário, `quick_check` e número de
violações de chaves estrangeiras. Ele não exporta registros nem credenciais:

```sh
python scripts/inspecionar_sqlite_migracao.py caminho/para/sauron.sqlite3
```

Use uma cópia consistente ou execute sem alterações concorrentes quando precisar
comparar o resultado com uma carga. Contagens iguais não comprovam igualdade de
conteúdo nem a integridade da auditoria. O comando retorna erro se a origem não
existir, não contiver as migrações Django ou falhar nas verificações estruturais.

O usuário inicial `sauron` continua superusuário e deve ser reservado à
preparação. A conta `sauron_app` recebe permissões operacionais e não pode
atualizar, apagar ou truncar a auditoria. A preparação aplica os grants depois
de cada migração. A configuração recusa uma role existente com privilégios de
administração, associações ou objetos próprios; trate manualmente roles externas
conflitantes. O arquivo `.env` continua contendo segredos administrativos e deve
ficar restrito ao operador. Migração de dados, restauração e TLS real ainda
exigem ensaio; permissões mínimas devem ser reavaliadas conforme as funções usadas.

## Garantia de backend

O `compose.postgres.yaml` configura `SAURON_EXIGIR_POSTGRES=1` em todos os
processos da aplicação. Com esse indicador, uma `DATABASE_URL` ausente ou SQLite
interrompe a inicialização, evitando abrir silenciosamente outro banco. Ele não
transfere dados por conta própria. O `compose.yaml` legado continua disponível
e exige uma migração planejada antes da troca da instalação.

Em 07/12/2026, um Compose PostgreSQL descartável foi iniciado localmente com
credenciais fictícias e rotinas sem rede. A preparação terminou, o processo web
informou backend PostgreSQL com a exigência ativada e `/api/saude/` respondeu
HTTP 200. O ensaio não confirmou TLS, acesso remoto, saúde continuada do
agendador ou migração dos dados do servidor. Os volumes do ensaio foram removidos.
