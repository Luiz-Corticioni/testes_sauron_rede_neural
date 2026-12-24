# Ensaio local de Compose PostgreSQL — 24/12/2026

Foi construída a imagem do Dockerfile no estado do código do commit `329388e`,
com cache das etapas de base e dependências. A imagem resultante foi usada em
um projeto Compose temporário, com volume de banco e volume de arquivos próprios,
porta efêmera vinculada a `127.0.0.1` e credenciais exclusivamente de ensaio.
O Compose foi validado com `config --quiet`, sem imprimir segredos.

A preparação e as migrações concluíram; PostgreSQL, web e agendador ficaram
`healthy`; `manage.py check --database default` não apresentou problemas,
`manage.py migrate --check` não identificou migrações pendentes e
`/api/saude/` respondeu HTTP 200. A rotina foi configurada sem rede e com
intervalo de 60 segundos. O projeto, seus volumes e seus arquivos temporários
foram removidos após o ensaio; a imagem de teste permaneceu localmente.

O teste usou HTTP apenas em localhost, PostgreSQL sem TLS na rede Docker local e
âncora de auditoria desabilitada para o ensaio descartável. Não comprova login,
SMTP, TLS, restauração de backup, reinício ou capacidade; tampouco é
homologação do servidor universitário. O uso do cache não equivale a uma
construção limpa com dependências e atualizações baixadas novamente.

Em ensaio separado, os módulos `tests.test_restauracao_postgres`,
`tests.test_backup`, `tests.test_revisao_backup` e
`tests.test_inspecionar_backup` executaram 22 testes em cada banco: todos
passaram em PostgreSQL isolado e dois testes específicos de PostgreSQL foram
ignorados em SQLite. O conjunto inclui restauração lógica direta em PostgreSQL
descartável e recusa de cópias incompatíveis ou com cadeia de auditoria
alterada. Não restaura arquivos externos, configurações, chaves ou âncoras da
instalação real e não verifica recuperação integral em produção.

Na mesma inspeção, projetos locais antigos já existentes apresentavam web e
agendador `unhealthy`. Em um deles, o heartbeat tinha data de 22/12 enquanto o
relógio do contêiner indicava 24/12; os processos permaneciam ativos, e havia
registros de rotina com código zero. O heartbeat expirado explica o sinal de
saúde daquele projeto, mas a causa da ausência de atualizações não foi
determinada. As instalações antigas não foram reiniciadas ou modificadas.

No PowerShell, uma tentativa inicial com variáveis do processo vazias impediu
a interpolação do arquivo de ensaio; removê-las permitiu prosseguir. Veja o
[procedimento para instâncias separadas](INSTANCIAS_SEPARADAS_POSTGRES.md).
