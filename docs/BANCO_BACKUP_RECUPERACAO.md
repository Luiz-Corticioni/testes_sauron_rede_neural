# Banco, backup e recuperação do Alethion

Esta é a referência de entrada para a configuração de banco e o planejamento de
recuperação. Ela descreve o código presente em 08/12/2026; não comprova a
configuração ou o estado dos dados do servidor universitário. Ensaios anteriores
e seus resultados continuam nos documentos históricos vinculados abaixo.

## Escolha o percurso

| Situação | Próximo passo |
|---|---|
| Instalação nova e demonstração local | Escolha um Compose e configure seu `.env` privado. Use dados de teste; consulte [Docker](DOCKER_TRABALHO_2.md) ou [ensaio PostgreSQL](MIGRACAO_POSTGRESQL.md). |
| Instalação já existente | Identifique banco, volumes, arquivos, versão, chaves e escritores antes de qualquer atualização; teste cópias e recuperação. |
| Troca de SQLite para PostgreSQL | Planeje com o responsável e siga o [plano de troca e retorno](PLANO_TROCA_ROLLBACK_POSTGRESQL.md). Não há transferência automática ao mudar o Compose ou a URL. |
| Backup lógico | Use a seção abaixo e teste a restauração com chave, código e destino adequados. |
| Recuperação após perda | Preserve a origem e as cópias disponíveis. O ensaio PostgreSQL é restrito a destino descartável; recuperação operacional ainda precisa ser homologada. |

## Qual banco a aplicação usa?

O padrão do Django é SQLite quando `DATABASE_URL` não define outro banco. O
`compose.yaml` disponibiliza o caminho SQLite em `/app/dados/sauron.sqlite3`,
mas uma `DATABASE_URL` presente no ambiente pode alterar o backend. Não conclua
qual banco está em uso apenas pelo nome do arquivo Compose.

O `compose.postgres.yaml` cria um ambiente separado com PostgreSQL 16, volume do
banco e volume de arquivos. Ele exige `DATABASE_URL` PostgreSQL e ativa
`SAURON_EXIGIR_POSTGRES=1`, recusando inicialização com banco ausente ou SQLite.
A preparação usa URL administrativa; web e agendador usam a conta operacional.
O driver `psycopg` consta em `requirements.txt`. Por padrão, a porta web desse
Compose é publicada em `127.0.0.1:2229` no host, não em toda a rede.

Para instalações novas separadas, o Compose permite arquivos de ambiente
distintos; consulte [instâncias PostgreSQL separadas](INSTANCIAS_SEPARADAS_POSTGRES.md).
Isso não fornece isolamento multiempresa dentro de uma única instalação.

O Compose PostgreSQL **não copia o SQLite nem os volumes anteriores**. O serviço
`preparar` executa preparação e pode criar grupos ou redefinir permissões: não
suba o conjunto completo sobre um destino planejado como vazio antes de uma
carga. O [plano de troca](PLANO_TROCA_ROLLBACK_POSTGRESQL.md) explica a ordem e
as salvaguardas. A saída normal de `docker compose config` pode revelar
segredos; para validar sem imprimir o conteúdo, use `config --quiet` com os
arquivos Compose efetivamente escolhidos.

O workflow de CI define um PostgreSQL 16 descartável, confirma o backend, aplica
migrações e executa a suíte Django. A conta e a senha são exclusivas do serviço
de teste; os testes precisam criar e limpar banco e não representam permissões
operacionais. A configuração do workflow não comprova que uma execução no GitHub
passou, nem obriga sua aprovação para merge sem regras no repositório. Consulte
os resultados da execução correspondente e mantenha os ensaios operacionais.

Em 08/12/2026, uma reprodução local do trabalho usou a imagem da aplicação e um
PostgreSQL 16 isolado, com PostgreSQL obrigatório: `check`, verificação de
migrações e migração passaram; a suíte Django executou 867 testes, com quatro
ignorados. Isso não é o resultado de uma execução hospedada pelo GitHub e não
homologa a instalação de produção.

## O que o backup lógico cobre

O comando `backup` cria um arquivo cifrado com a chave `SAURON_BACKUP_KEY`, no
diretório `backups` de `SAURON_DATA_DIR`. Ele pode ser usado com os bancos
suportados; não é um dump nativo PostgreSQL nem um backup do volume inteiro.

| Componente | Tratamento |
|---|---|
| Registros incluídos no backup lógico | Incluem usuários, hashes de senha, grupos, permissões, dispositivos TOTP e auditoria. Confirme dados e integridade após restaurar. |
| Sessões, credenciais de API e limites temporários de acesso | São excluídos; usuários terão de entrar novamente e credenciais de API deverão ser reemitidas. |
| Arquivos externos, chaves, `.env` e âncoras de auditoria | Não são restaurados pelo comando; precisam de preservação, proteção e teste próprios. |
| Cópias externas | `SAURON_BACKUP_DESTINO_ADICIONAL` é opcional; outro caminho só oferece independência real se estiver em destino separado. A retenção automática não limpa essa cópia. |

Proteja separadamente chaves e cópias, limite o acesso e teste a recuperação.
O sucesso do comando e a comparação de bytes não substituem uma restauração.
Uma âncora posterior ao backup pode apontar registros que o banco restaurado não
contém e, corretamente, gerar divergência. Preserve a âncora e as cópias, apure
o período ausente e avalie a recuperação com o responsável; não descarte a
âncora posterior para fazer a verificação parecer bem-sucedida.
Uma âncora válida também pode representar apenas um prefixo da cadeia: eventos
posteriores a ela podem existir sem estarem cobertos por essa âncora. A validade
não comprova que o registro mais recente esteja ancorado nem que a cópia da
âncora seja a última disponível; confira a cabeça e o horário com o coletor
independente antes de tirar conclusões.
O formato histórico não registra a revisão das migrações; o formato opcional v2
inclui os nomes das migrações. Restauradores antigos não reconhecem v2. Não
descarte backups existentes ao adotar o novo formato.

## Criar e inspecionar um backup

Identifique primeiro o ambiente e a chave correta, verifique espaço e defina uma
janela consistente com o responsável. Preserve também arquivos, configuração,
chaves e âncoras por procedimentos próprios. O exemplo abaixo executa no ambiente
Python já configurado para a instalação, a partir da pasta de `manage.py`:

```sh
python manage.py backup
python manage.py backup --versionado
```

São **duas gravações separadas**: execute o formato ou os formatos necessários à
estratégia de recuperação, não suponha que um substitua o outro. O comando mostra
o caminho criado. No Compose PostgreSQL, com o serviço `sauron` em execução, o
equivalente para v2 é:

```sh
docker compose -f compose.postgres.yaml exec sauron python manage.py backup --versionado
```

O caminho mostrado é dentro do contêiner; confirme como o volume ou destino
adicional será preservado fora do host. Não publique caminhos sensíveis, `.env`,
chaves ou dados reais. Ao interromper escritores para uma janela de troca, planeje
previamente como executar o backup com acesso ao banco: `exec` exige contêiner em
execução e não deve ser usado supondo que um serviço parado responderá.

Para inspecionar um arquivo acessível no mesmo ambiente e com a chave correta:

```sh
python manage.py inspecionar_backup --arquivo /caminho/backup.json.fernet
```

Para um backup v2, `--comparar-banco` compara os nomes das migrações do arquivo
com os do banco configurado **para esse processo**. Backups sem manifesto têm
resultado desconhecido; divergência ou desconhecimento gera erro nessa comparação.
Mesmo quando coincidem, a inspeção não verifica registros, cadeia, esquema físico,
arquivos externos nem autenticidade de origem. Detalhes e retenção por formato:
[ensaio de restauração](ENSAIO_RESTAURACAO_POSTGRESQL.md).

## Restauração e retorno

- **SQLite legado:** `restaurar_backup --arquivo ... --saida ...` cria um arquivo
  SQLite novo e verifica a cadeia; não sobrescreve o banco em uso. Planeje e teste
  os arquivos e segredos externos separadamente.
- **PostgreSQL:** `ensaiar_restauracao_postgres` carrega diretamente o backup
  lógico em um banco vazio, dedicado e descartável cujo nome começa por
  `sauron_migracao_`. A ferramenta exige confirmação explícita, confere dados e
  cadeia e não cria SQLite intermediário. O processo usa memória para backup e
  carga; seu resultado não é uma recuperação de produção homologada. Siga os
  pré-requisitos e comandos do [ensaio](ENSAIO_RESTAURACAO_POSTGRESQL.md).
- **Retorno após troca:** antes da primeira escrita no destino, ainda é preciso
  conferir configurações, arquivos e âncoras. Após escritas em PostgreSQL, a cópia
  SQLite não contém essas alterações: não há migração inversa ou reconciliação
  automática. Preserve ambos os lados e decida o tratamento com o responsável,
  conforme o [plano de troca e retorno](PLANO_TROCA_ROLLBACK_POSTGRESQL.md).

Não remova volumes ou salvaguardas de ensaio para acelerar a recuperação. A
homologação no servidor deve incluir login, MFA, permissões, integrações,
arquivos, chaves, âncoras, TLS, carga representativa e teste de retorno. Ensaios
locais e o estado `healthy` não demonstram que esses passos foram concluídos.
