# Ensaio Compose com aliases de scanner — 26/12/2026

O código do commit `295a40a` foi construído localmente com o Dockerfile do
projeto; o build reutilizou camadas de base e dependências em cache. Um projeto
Compose descartável separado usou `compose.postgres.yaml`, PostgreSQL 16,
credenciais fictícias, volumes exclusivos e porta HTTP dinâmica vinculada a
`127.0.0.1`. A configuração passou em `docker compose config --quiet`.

A preparação terminou com código zero; PostgreSQL, web e agendador atingiram
`healthy`. `/api/saude/` respondeu HTTP 200, `manage.py check --database default`
passou e `showmigrations inventario` mostrou `0064`, `0065`, `0066` e `0067`
aplicadas. Os contêineres, volumes e rede do projeto de ensaio foram removidos;
as imagens construídas permaneceram no cache local.

O [CI do commit `295a40a`](https://github.com/Luiz-Corticioni/testes_sauron_rede_neural/actions/runs/51868856368)
concluiu todos os jobs com sucesso, incluindo validações Ubuntu e Windows,
PostgreSQL e imagem. No Windows local, a suíte Django desse mesmo código passou
com 1.105 testes e 24 ignorados. Cinco ensaios JavaScript dirigidos do dashboard,
laboratório 3D e WebGL também passaram. A documentação posterior não altera o
código executado; seu próprio CI deve ser acompanhado separadamente.

O teste usou HTTP local, PostgreSQL sem TLS na rede descartável, rotinas sem rede
e âncora externa de auditoria desabilitada. Não avaliou SMTP, login, acesso
externo, recuperação integral, persistência após reinício, capacidade ou dados
reais. O resultado não homologa o servidor universitário nem demonstra uma
reconstrução limpa das dependências.
