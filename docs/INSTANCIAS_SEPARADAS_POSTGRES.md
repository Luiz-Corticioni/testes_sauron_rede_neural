# Instâncias PostgreSQL separadas

O Compose PostgreSQL aceita `SAURON_ENV_FILE` para escolher o arquivo de ambiente
dos serviços. Quando ausente, continua usando `.env`. Um nome de projeto Compose
distinto cria nomes de rede e volumes distintos, desde que não haja sobreposições
com nomes fixos ou volumes externos. Isso permite instalações independentes;
**não implementa multiempresa dentro de uma instalação**, isolamento contra um
administrador do mesmo host, nem compartilhamento ou comparação entre empresas.

## Configurar instalações novas

Em diretório autorizado, crie um arquivo privado separado para cada instalação,
com chaves, senhas de banco e credenciais próprias. O gerador não sobrescreve:

```sh
python scripts/preparar_ambiente.py --saida .env.empresa-a
python scripts/preparar_ambiente.py --saida .env.empresa-b
```

Edite cada arquivo: configure `POSTGRES_PASSWORD`, `DATABASE_ADMIN_URL` para o
usuário administrativo `sauron` do serviço `postgres`, e `DATABASE_URL` para a
conta operacional planejada. No Compose PostgreSQL o hostname do serviço é
`postgres` e o banco padrão se chama `sauron`; siga [a configuração do banco](BANCO_BACKUP_RECUPERACAO.md).
Codifique corretamente caracteres especiais das credenciais na URL. Em cada
arquivo, acrescente seu próprio caminho e porta web distintos, por exemplo:

```dotenv
SAURON_ENV_FILE=.env.empresa-a
SAURON_POSTGRES_PORT=2231
```

O arquivo B deve apontar para `.env.empresa-b` e outra porta. Não reutilize
segredos entre organizações. Restrinja os arquivos e backups a responsáveis
autorizados. Os exemplos de nome não atribuem propriedade ou permissão aos
dados; cada implantação precisa de regras de rede, contas, retenção e backup.
Configure `SAURON_ALLOWED_HOSTS` e `SAURON_CSRF_TRUSTED_ORIGINS` com o host,
esquema e porta efetivamente usados por cada instalação. As origens geradas
para localhost não incluem automaticamente as portas de exemplo. Em rede,
planeje HTTPS e cookies seguros conforme o proxy escolhido.
Variáveis já exportadas no shell têm precedência sobre `--env-file` no Compose.
Antes de executar os comandos, elimine do ambiente de execução valores herdados
que possam sobrescrever `SAURON_ENV_FILE`, `DATABASE_URL`, `DATABASE_ADMIN_URL`,
`POSTGRES_PASSWORD` ou portas. `config --quiet` só verifica a sintaxe; ele não
garante que as credenciais, o banco ou os volumes sejam os pretendidos.

No PowerShell, inclusive uma variável existente com valor vazio pode prevalecer
sobre o arquivo e fazer o Compose informar que uma variável obrigatória está
ausente. Em um **novo processo de PowerShell dedicado à implantação**, remova
somente as variáveis que se pretende obter do arquivo privado:

```powershell
$nomesCompose = 'SAURON_ENV_FILE', 'DATABASE_URL', 'DATABASE_ADMIN_URL', 'POSTGRES_PASSWORD', 'SAURON_POSTGRES_PORT', 'SAURON_BIND_ADDRESS'
foreach ($nome in $nomesCompose) { Remove-Item -LiteralPath "Env:$nome" -ErrorAction SilentlyContinue }
```

Isso afeta o processo atual, não modifica o `.env` nem a configuração persistida
do Windows. Não imprima `docker compose config`, variáveis de ambiente ou URLs
com credenciais ao diagnosticar.

Valide sem imprimir o conteúdo das configurações, pois ele contém segredos:

```sh
docker compose --env-file .env.empresa-a -p alethion-a -f compose.postgres.yaml config --quiet
docker compose --env-file .env.empresa-b -p alethion-b -f compose.postgres.yaml config --quiet
```

Após revisar portas e destino, use os mesmos argumentos em `up -d --build`.
Não use a sobreposição `compose.faculdade.yaml` para esta finalidade: ela fixa
nomes de projeto e contêiner. Um projeto Compose diferente aponta para volumes
diferentes e pode parecer uma instalação vazia; não troque o nome de um projeto
existente esperando encontrar seus dados. Para qualquer instalação com dados,
planeje migração e recuperação previamente; este procedimento não copia bancos.

## Verificação e limites

`python scripts/verificar_isolamento_compose.py` verifica, sem iniciar serviços,
arquivos fictícios separados, portas, nomes de volumes e compatibilidade do
`.env` padrão. O CI executa essa verificação. Em 13/12/2026, um ensaio local
criou dois projetos Compose descartáveis e apenas seus serviços PostgreSQL:
uma tabela criada no banco A estava ausente do B. Os projetos foram removidos
após o teste. A aplicação web, usuários, TLS, backups e recuperação não foram
homologados nesse ensaio; a separação entre instalações depende da configuração
completa e não equivale a isolamento multi-inquilino comprovado.

No mesmo dia, um segundo ensaio local iniciou **uma** instalação completa em
localhost com Compose PostgreSQL e arquivo de ambiente alternativo. Após ajustar
as URLs para `sslmode=disable` na rede Docker descartável, preparação e migrações
até 0062 concluíram; PostgreSQL, web e agendador ficaram saudáveis; a saúde HTTP
respondeu 200 e a web usou a conta operacional `sauron_app`. O `check --deploy`
apontou quatro avisos relativos a HTTPS e cookies seguros, coerentes com o HTTP
local escolhido para o ensaio. Não foram testados login, SMTP, recuperação nessa
implantação ou acesso externo. O modo sem TLS não deve ser generalizado para
redes não confiáveis; para TLS no banco, siga a configuração e certificados
adequados ao ambiente. Esse ensaio não é homologação universitária.

Um terceiro ensaio iniciou duas instalações completas simultâneas no mesmo host,
com nomes de projeto, arquivos de ambiente, credenciais, portas, bancos e
volumes distintos. Ambas responderam HTTP 200 em localhost; uma sala fictícia
criada pela aplicação A foi encontrada em A e não em B. As duas instalações e
seus volumes descartáveis foram removidos. O teste não avaliou tentativas de
acesso cruzado por usuários, ataques ao host, TLS, backup ou recuperação, e
não transforma as instalações em uma única aplicação multiempresa.
