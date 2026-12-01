# Validação da entrega — 1º de dezembro de 2026

Este registro descreve ensaios locais da branch de trabalho, não uma garantia de
ausência de defeitos nem a homologação do servidor operacional.

## Imagem e persistência

- Imagem construída com o Dockerfile do projeto; arquivos estáticos coletados.
- Compose isolado, com volume próprio e porta local: serviço web e agendador
  iniciaram; a preparação aplicou migrações. `manage.py check` e `diagnosticar`
  passaram. O serviço de preparação ter encerrado com código zero é esperado.
- Aurora conturbada carregada: 50 ativos, 32 vulnerabilidades e 264 incidências
  pendentes no painel. Recriação da aplicação e do agendador preservou o volume;
  50 ativos e 32 vulnerabilidades continuaram disponíveis.
- Auditoria verificada após a recriação: 570 registros e âncora íntegros.
- Backup lógico cifrado restaurado em novo arquivo SQLite: 50 ativos presentes.
  Isso não ensaia recuperação no servidor nem restaura automaticamente chaves,
  arquivos externos ou âncoras. Para PostgreSQL, veja o
  [ensaio específico em ambiente descartável](ENSAIO_RESTAURACAO_POSTGRESQL.md).
- `check --deploy` emitiu avisos relativos a HTTPS, cookies e HSTS na instância
  local de teste, configurada intencionalmente para HTTP em loopback. A validação
  da configuração HTTPS real permanece necessária antes de exposição externa.

## Interface e testes

- No contêiner novo: login, TOTP, painel Aurora, simulação Monte Carlo,
  seleção de CVE e atualização da superfície 3D, com câmera de topo.
- Abertura e retorno dos 13 grupos de menus do terminal com conta de teste.
  Isso não representa uma execução manual de todas as ações de cada submenu.
- Em ensaios anteriores desta branch: suíte Django em SQLite e PostgreSQL,
  testes JavaScript e pytest, além de fluxos web de cadastro, NVD, FIRST, KEV,
  SSVC e visualização 3D. Os resultados e limitações específicos dos demais
  ensaios estão nos relatórios correspondentes.
- A suíte executada na imagem precisa montar os testes e `.github` somente para
  leitura: esses arquivos não são distribuídos na imagem operacional. Resultado:
  675 testes, sem falhas, 10 ignorados, em SQLite. Alertas de serviços externos
  simulados são esperados em alguns testes negativos.

## Pendente antes da operação real

Testar no servidor autorizado: estado e versões do Docker, composição e volumes,
HTTPS, migração e recuperação a partir de cópia verificada, chaves e âncoras,
usuários e MFA, configuração SMTP, agendador, fontes externas, logs e
monitoramento. Coordenar qualquer alteração com o responsável pelo servidor.
Integrações de produção, permissão de acesso remoto e testes de duração não são
comprovados pelos ensaios locais. A expiração de MFA durante um formulário e a
paginação/ordenação da consulta pública de CVEs merecem revisão adicional.
