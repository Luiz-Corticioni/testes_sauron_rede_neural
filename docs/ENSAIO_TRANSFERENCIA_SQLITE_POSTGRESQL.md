# Ensaio de transferência SQLite → PostgreSQL

Esta ferramenta é experimental e funciona apenas em ambientes descartáveis e
isolados. Não é um procedimento de migração de produção ou restauração de backup.
O comando recusa um destino cujo nome não comece por `sauron_migracao_` e exige
`--destino-descartavel`. O banco não deve ter serviços conectados.

## Como funciona

O comando `ensaiar_migracao_sqlite_postgres` recebe um SQLite existente e usa a
API de backup do SQLite para gerar uma cópia temporária consistente, considerando
transações confirmadas em WAL. A cópia temporária contém dados sensíveis em claro
e fica em diretório temporário privado até a conclusão; dimensione e proteja o
armazenamento. A origem deve estar acessível em leitura, inclusive seus arquivos
WAL/SHM quando necessários. Não use `immutable=1` para ignorar um WAL ativo.

O comando verifica integridade, chaves estrangeiras, cadeia de auditoria com a
chave configurada e igualdade dos esquemas e migrações. Recusa tabelas
desconhecidas e dados pré-existentes no destino, à exceção dos metadados Django
e das duas linhas técnicas em estado inicial criadas pelas migrações. Os
metadados gerados são substituídos pelos da origem dentro da transação. Portanto,
o destino deve ser dedicado e descartável, mesmo se parecer vazio.

Após obter bloqueio exclusivo nas tabelas do destino, a carga preserva modelos,
IDs e tabelas automáticas de relacionamento, incluindo credenciais de API e
contadores operacionais. Sessões Django são deliberadamente excluídas; usuários
devem autenticar-se novamente. Cada modelo e suas tabelas de relacionamento são
comparados campo a campo com a cópia de origem. A cadeia é verificada novamente,
as sequências são ajustadas e as restrições são conferidas antes do commit.
Os dados de cada modelo são processados em memória: o consumo precisa ser medido
para bases grandes. Sequências PostgreSQL não são transacionais; após falha na
etapa de ajuste, descarte e recrie o banco de ensaio.

## Preparação e execução

1. Crie um PostgreSQL de laboratório novo, isolado dos serviços, com nome
   `sauron_migracao_` seguido de um identificador; configure `DATABASE_URL`
   administrativa para esse banco, sem expor credenciais em comandos ou logs.
2. Configure a chave `SAURON_AUDIT_HMAC_KEY` da origem. Uma chave errada invalida
   elos HMAC v2; uma cadeia vazia ou composta só por elos v1 não confirma a chave.
3. No destino, aplique apenas `python manage.py migrate --noinput`. Não execute
   `preparar_servidor`, `configurar_grupos` ou seed antes da carga, pois criam
   dados que fazem o teste de destino vazio recusar a operação.
4. Em uma cópia da origem, execute:

   ```sh
   python manage.py ensaiar_migracao_sqlite_postgres --origem /caminho/copia.sqlite3 --destino-descartavel
   ```

5. Revise o resultado, teste a aplicação com a conta restrita e execute auditoria
   e testes funcionais. Arquivos externos, âncoras, segredos e integrações não
   são transferidos pelo comando. Não apague ou altere a base original.

## Evidências desta etapa — 01/12/2026

Uma cópia da Aurora local foi transferida para bancos PostgreSQL descartáveis.
No ensaio final, foram conferidos os campos dos modelos e relacionamentos e a
cadeia de auditoria; havia 30 ativos, 32 incidências, 8 observações EPSS e 153
registros de auditoria no destino. Uma segunda tentativa no mesmo banco foi
recusada e as contagens permaneceram. As sessões não foram migradas.

Um teste automatizado adicional usou dados sintéticos com usuário, grupo e
credencial de API: confirmou preservação, sequência de IDs e continuidade da
auditoria; rejeitou chave de auditoria incorreta, repetição e falha simulada
durante a carga, verificando rollback dos registros e metadados. Dez testes de
migração e concorrência passaram em PostgreSQL; seis testes dirigidos em SQLite
passaram, com o teste exclusivo de PostgreSQL ignorado.

Há também um [ensaio de restauração em PostgreSQL](ENSAIO_RESTAURACAO_POSTGRESQL.md)
que usa SQLite temporário. Ainda faltam restauração operacional, validação de âncoras
externas, arquivos e segredos, ensaios de volume e duração e homologação da
troca e retorno no servidor real. O ensaio não garante operação em produção.
