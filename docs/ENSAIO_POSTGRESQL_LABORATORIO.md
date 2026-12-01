# Ensaio PostgreSQL isolado — 01/12/2026

Um laboratório local separado foi criado a partir do commit `1655ce8`, com o
Compose PostgreSQL, imagem própria construída no Docker Desktop e credenciais
geradas para esse ensaio. A comunicação sem TLS foi usada somente na rede
Docker de laboratório. Nenhum banco SQLite existente foi migrado ou alterado.

## Resultados

* PostgreSQL 16 Alpine ficou saudável; a preparação aplicou as migrações e
  terminou com sucesso. Aplicação e agendador iniciaram, e `/api/saude/`
  respondeu HTTP 200 no loopback.
* `seed_demo --empresa` criou dados fictícios no PostgreSQL novo: 30 ativos,
  8 vulnerabilidades, 32 incidências e 8 observações EPSS. Esses dados foram
  gerados novamente, não copiados da base SQLite.
* As mesmas contagens permaneceram após reiniciar web e agendador e, depois,
  o próprio PostgreSQL. A cadeia de auditoria foi verificada após o reinício;
  âncoras externas não fizeram parte do ensaio.
* Os gatilhos `auditoria_sem_update`, `auditoria_sem_delete` e
  `auditoria_sem_truncate` estavam presentes na tabela de auditoria.
* A suíte Django desse commit executou 658 testes em PostgreSQL, com sucesso e
  três ignorados. Foi usado um banco Django de testes separado do banco da
  demonstração. O teste não comprova TLS, envio real de e-mail, fontes externas,
  carga operacional ou restauração para PostgreSQL.

Separadamente, os testes da nova ferramenta de inspeção SQLite passaram no
Windows, incluindo leitura com transações confirmadas em WAL e detecção de
violação de chave estrangeira. A ferramenta apenas relata contagens e estrutura;
não transfere registros nem comprova igualdade de dados entre bancos.

## Pendências antes da troca

O usuário PostgreSQL criado pelo Compose de laboratório é superusuário e possui
privilégios de criar bancos e roles. É necessário separar uma identidade de
administração/migrações da identidade operacional, restringir permissões e
retestar a aplicação e os gatilhos. Também falta configurar e testar TLS e as
demais condições reais de implantação.

A carga de dados SQLite para PostgreSQL, a restauração diretamente para
PostgreSQL, a verificação de todos os dados e a migração do servidor de produção
continuam pendentes. A Aurora sintética deste laboratório não é prova de que a
base existente foi migrada.
