# Ensaio de restauração de backup em PostgreSQL

`ensaiar_restauracao_postgres` restaura o backup lógico cifrado do Sauron em um
banco PostgreSQL de ensaio. É um processo experimental para banco vazio e
descartável; não sobrescreve uma instalação operacional nem substitui um plano
de recuperação de produção.

Em 14/12/2026, os cinco testes `tests.test_restauracao_postgres` passaram no
commit `7571821`, com PostgreSQL 16 descartável, incluindo restauração direta e
recusa de exemplos incompatíveis ou com cadeia adulterada. O banco e a rede
criados para o ensaio foram removidos. O teste não envolveu dados, chaves,
arquivos externos ou a implantação do servidor universitário.

## Fluxo e limites

1. A ferramenta exige o sinalizador `--destino-descartavel` e um PostgreSQL
   cujo nome comece por `sauron_migracao_`.
2. O backup Fernet é decifrado em memória; o procedimento recusa formato
   incompleto, modelos proibidos e registros duplicados. Não cria SQLite ou
   arquivo de fixture em claro durante a restauração.
3. O ensaio confere migrações e tabelas conhecidas, obtém trava consultiva e
   bloqueia as tabelas. Recusa destino preenchido. Em transação, carrega os
   registros, compara seus campos e relacionamentos, valida a cadeia de
   auditoria e verifica restrições antes do commit.

O processo usa diretamente o backup lógico da aplicação; não é `pg_restore` e
não restaura objetos arbitrários do PostgreSQL. O backup e a carga são
processados em memória, que deve ter capacidade suficiente. Após
falha no ajuste das sequências, descarte e recrie o destino, pois sequências
PostgreSQL não revertem com a transação. Uma falha de limpeza temporária pode
ocorrer depois do commit; diante de qualquer erro, inspecione o banco descartável
antes de repetir o ensaio, sem presumir que ele esteja vazio.

O backup cifrado é escrito primeiro em arquivo temporário no diretório de
destino, sincronizado e relido para comparar os bytes antes da publicação sem
sobrescrita. A cópia adicional usa o mesmo procedimento. Se ela falhar, o backup
principal permanece e a retenção não remove cópias anteriores nessa tentativa.
Uma interrupção abrupta pode deixar arquivos ocultos `.backup-*.tmp`; examine-os
e remova-os somente após confirmar que não há backup em execução. A verificação
de bytes não garante persistência após falha de energia nem substitui um ensaio
de restauração. A cópia adicional precisa estar em outro destino para fornecer
redundância de fato.
Em sistemas POSIX, a publicação exige suporte a hard links no sistema de
arquivos do destino; quando indisponível, a operação falha sem publicar o arquivo.

O backup lógico atual preserva usuários, hashes de senha, grupos, permissões,
dispositivos TOTP e auditoria. Ele exclui sessões, credenciais API, limites de
login e de origem API, e limpa dados temporários de códigos de e-mail. Credenciais
API deverão ser novamente emitidas se esse backup for usado para recuperação.
Arquivos externos, âncoras, chaves e configurações não são restaurados pelo
comando. Uma restauração bem-sucedida não valida a disponibilidade desses itens.
O formato histórico não identifica a revisão das migrações da origem: campos
ausentes em backups antigos podem receber os valores padrão do esquema atual.
Compare os dados relevantes após restaurar e não trate essa verificação como
prova de equivalência de esquema entre versões.

O comando `python manage.py backup --versionado` cria um envelope opcional v2
que inclui, dentro da cifra, os nomes das migrações aplicadas na origem. Na
restauração, o conjunto precisa coincidir exatamente com o destino, ou a carga
é recusada. A mesma comparação vale para a restauração SQLite legada. Coincidência
de nomes não garante que os arquivos das migrações ou o esquema físico sejam
idênticos; continue conferindo dados, restrições e auditoria após o ensaio.

O formato padrão e os backups já existentes continuam aceitos. O modo v2 é
opt-in: agendador e comando sem a opção continuam produzindo o formato antigo.
Versões anteriores do Sauron não reconhecem o envelope v2; antes de uma possível
reversão de versão, preserve também um backup no formato antigo e teste sua
restauração com a versão que será usada. Nunca descarte cópias existentes apenas
porque o backup versionado foi criado.

A retenção é aplicada separadamente a cada formato no destino principal; por
exemplo, retenção 7 permite até sete históricos e sete v2. A classificação
verifica o conteúdo cifrado, inclusive v2 antigos sem marca no nome. Arquivos
corrompidos, inacessíveis ou protegidos por outra chave são preservados e geram
aviso, podendo elevar o uso de disco. Essa verificação relê backups anteriores e
pode custar tempo e memória. A cópia adicional não recebe retenção automática.

Para inspecionar sem restaurar, execute:

```sh
python manage.py inspecionar_backup --arquivo /caminho/backup.json.fernet
```

Acrescente `--comparar-banco` para
comparar o manifesto com as migrações do banco configurado; backups históricos
recebem resultado desconhecido. Com essa opção, resultados diferentes ou
desconhecidos geram saída de erro para evitar aprovação automática. A saída contém somente resumo, quantidade e hash
do arquivo cifrado. Ela não valida os registros, a cadeia de auditoria, o esquema
físico, os arquivos externos nem quem criou o backup; não substitui restauração.

## Ensaio isolado

1. Crie um banco PostgreSQL novo e dedicado chamado `sauron_migracao_*`, sem web,
   agendador ou outros clientes conectados. Configure a `DATABASE_URL`
   administrativa para ele e aplique somente `python manage.py migrate --noinput`.
2. Configure, de modo privado, `SAURON_BACKUP_KEY` do backup e a
   `SAURON_AUDIT_HMAC_KEY` da origem. Não publique as chaves ou URLs.
3. Execute com um backup de ensaio:

   ```sh
   python manage.py ensaiar_restauracao_postgres --arquivo /caminho/backup.json.fernet --destino-descartavel
   ```

4. Verifique os dados, a cadeia e as âncoras externas, permissões, login/MFA,
   integrações e arquivos em ambiente isolado. Faça essas verificações antes de
   planejar qualquer troca operacional. Não elimine os dados ou backups antigos.

## Evidências — 01/12/2026

Em ensaio automatizado posterior, um backup versionado de PostgreSQL foi
restaurado em banco de teste após copiar separadamente uma âncora de auditoria.
A cadeia com a cópia da âncora passou na verificação; adulterar seu hash ou
remover a cópia causou rejeição quando a âncora era obrigatória. A reposição da
cópia original restabeleceu a verificação. Os cinco testes deste módulo passaram
em PostgreSQL 16 descartável; em SQLite passaram três e dois foram ignorados por
exigirem PostgreSQL. O arquivo de âncora e o backup estavam no mesmo host e o
teste não demonstra armazenamento independente ou recuperação integral.

O ensaio também criou um evento e uma âncora depois do backup. Quando essa
âncora posterior foi conferida contra o banco restaurado, a verificação apontou
divergência. Isso é esperado se o backup não contém a história posterior: não
descarte nem substitua uma âncora posterior para ocultar a divergência. Preserve
as cópias, identifique o período ausente e avalie a recuperação com o responsável.

Um backup cifrado gerado a partir de PostgreSQL foi restaurado em outro banco
PostgreSQL descartável usando o fluxo anterior, com SQLite intermediário. O resultado continha 30 ativos, 8 vulnerabilidades,
32 incidências, 8 observações EPSS e 134 registros de auditoria; a cadeia estava
íntegra. A verificação foi repetida com a conta operacional restrita. A âncora
externa não foi verificada.

O teste automatizado usou outra origem sintética, com usuário, grupo, TOTP e
credencial API: confirmou os itens preservados e a exclusão deliberada da
credencial e da sessão. O ensaio recusou backup corrompido, chave de backup
incorreta, chave de auditoria incorreta e repetição em destino preenchido.
Doze testes dirigidos de restauração, migração e concorrência passaram em
PostgreSQL; cinco testes dirigidos passaram em SQLite, com dois testes
exclusivos de PostgreSQL ignorados.

Em 07/12/2026, testes automatizados da restauração direta usaram backups de
SQLite e PostgreSQL e verificaram preservação de dados, autenticação e MFA,
auditoria, recusa de destino preenchido e reversão após cadeia adulterada ou
divergência simulada. O ensaio não valida a âncora externa nem a recuperação
de arquivos que não fazem parte do backup.

A homologação com volumes e carga representativos, TLS e chaves reais, cópias
externas, restauração operacional para PostgreSQL e rollback no servidor real
continuam pendentes. Não há evidência de que o servidor operacional foi tocado.
