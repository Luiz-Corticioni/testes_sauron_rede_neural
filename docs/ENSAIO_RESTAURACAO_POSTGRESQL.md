# Ensaio de restauração de backup em PostgreSQL

`ensaiar_restauracao_postgres` restaura o backup lógico cifrado do Sauron em um
banco PostgreSQL de ensaio. É um processo experimental para banco vazio e
descartável; não sobrescreve uma instalação operacional nem substitui um plano
de recuperação de produção.

## Fluxo e limites

1. A ferramenta exige o sinalizador `--destino-descartavel` e um PostgreSQL
   cujo nome comece por `sauron_migracao_`.
2. O backup Fernet é decifrado e restaurado primeiro em um SQLite temporário.
   O procedimento existente aplica o esquema e valida a cadeia de auditoria.
3. O SQLite temporário é transferido para o PostgreSQL pelo ensaio de migração,
   que valida esquema, dados e auditoria, bloqueia as tabelas do destino e
   recusa um destino preenchido. Depois, arquivos temporários são removidos.

O processo usa SQLite como intermediário; não é um restaurador nativo PostgreSQL.
O diretório temporário contém dados sensíveis em claro e precisa de proteção e
espaço suficiente. O backup e partes da carga são processados em memória. Após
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

Um backup cifrado gerado a partir de PostgreSQL foi restaurado em outro banco
PostgreSQL descartável. O resultado continha 30 ativos, 8 vulnerabilidades,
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

A homologação com volumes e carga representativos, TLS e chaves reais, cópias
externas, restauração operacional para PostgreSQL e rollback no servidor real
continuam pendentes. Não há evidência de que o servidor operacional foi tocado.
