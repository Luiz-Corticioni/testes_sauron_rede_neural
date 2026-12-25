# Ensaio local: inicialização PostgreSQL por TCP — 25/12/2026

Durante um ensaio temporário, `pg_isready` sem host respondeu pelo socket na
fase inicial de um PostgreSQL recém-criado, antes de a aplicação conseguir
conectar por TCP. O Compose passou a verificar `127.0.0.1` dentro do contêiner.
Essa checagem indica disponibilidade TCP, não comprova credenciais, migrações
ou a saúde da aplicação. A preparação continua sendo uma etapa separada.

Foi construída a imagem local do código no commit `2a332ae`, com a alteração
de Compose em teste e cache de camadas de base e dependências. Um projeto
Compose descartável usou PostgreSQL 16, seus próprios volumes, porta HTTP
temporária vinculada a `127.0.0.1` e senhas fictícias. A configuração passou
em `config --quiet`; a preparação e as migrações terminaram; os serviços de
banco, web e agendador chegaram a `healthy`; a saúde HTTP respondeu 200 e
`manage.py check --database default` passou.

Um registro de sala fictício persistiu após reiniciar banco, web e agendador,
com nova resposta HTTP 200. Um arquivo fictício escrito pela web foi lido pelo
agendador e permaneceu após reiniciar a web. O projeto, seus dois volumes, a
imagem identificada do ensaio e os arquivos temporários foram removidos; outras
instalações não foram tocadas. O verificador de configuração do projeto foi
executado após incluir a exigência da checagem TCP.

O ensaio usou HTTP local, conexão PostgreSQL sem TLS na rede descartável,
rotinas sem rede e âncora de auditoria desabilitada. Não testou SMTP, login,
recuperação integral, acesso externo, atualizações de dados reais nem capacidade.
O uso de cache não equivale a reconstrução limpa das dependências; este ensaio
não homologa o servidor universitário.
