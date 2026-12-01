# PostgreSQL: primeira etapa da migração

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
DATABASE_URL=postgresql://sauron:SUBSTITUA_POR_SENHA_FORTE@postgres:5432/sauron?sslmode=disable
SAURON_POSTGRES_PORT=2229
SAURON_CSRF_TRUSTED_ORIGINS=http://127.0.0.1:2229,http://localhost:2229
```

As senhas devem ser idênticas. Caracteres especiais na senha dentro da URL devem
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
banco e os arquivos; não copia o volume anterior. A URL de conexão é utilizada
por preparação, aplicação e agendador. Para usuários novos, use os comandos de
cadastro e MFA do guia Docker. Preserve as chaves originais de auditoria e backup
ao ensaiar uma futura migração de dados: chaves novas não validam dados antigos.

Antes de reconfigurar uma instalação real, identifique o banco SQLite e os
volumes, interrompa escritas em uma janela controlada, faça backup cifrado e
ensaie sua restauração. A cópia lógica atual omite sessões e algumas credenciais
e contadores operacionais; a restauração existente cria somente SQLite. É preciso
implementar e testar uma carga para PostgreSQL que preserve identidades, relações,
sequências e cadeia de auditoria, além de conferir contagens e fluxos de login,
MFA, cenários e arquivos. Somente após testes de integridade, rollback e backup
de PostgreSQL deve ocorrer a mudança definitiva. Não apague o SQLite ou volumes
antigos durante o ensaio.

O Compose e o driver foram preparados nesta etapa; a validação em servidor
PostgreSQL real deve ser registrada para cada ambiente antes de uso operacional.

## Conferência da origem SQLite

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

No Compose de laboratório, o usuário `sauron` inicial também é superusuário do
PostgreSQL. Antes de produção, separe a identidade administrativa da identidade
da aplicação, aplique privilégios mínimos e ensaie as migrações e os gatilhos
de auditoria sob essas permissões. A configuração atual não faz essa separação.
