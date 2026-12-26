# Retomada priorizada do Alethion

Ponto de partida: branch `evolucao-rastreabilidade-contexto`, código até
`5aa2ae0` e atualizações documentais posteriores. Verifique o commit local e o
remoto antes de trabalhar; não suponha que esta branch esteja na `main`. Este
roteiro organiza o trabalho restante: não declara o projeto pronto para produção.

## Prioridade 1 — Recuperação verificável

- Em instalação descartável, documente e ensaie recuperação de banco, arquivos,
  configuração, chave do backup e âncoras de auditoria. Utilize cópias fictícias
  em armazenamento separado e confira permissões, acesso e cadeia. Uma cópia em
  outra pasta do mesmo host não demonstra recuperação após perda do host.
- O backup lógico foi restaurado em outro banco da mesma instância; esse ensaio
  não recuperou integralmente uma instalação. Siga os pré-requisitos de
  [banco e recuperação](BANCO_BACKUP_RECUPERACAO.md) e registre exatamente o que
  foi e o que não foi restaurado. Não execute limpeza ou migração sobre dados reais.
- Um [ensaio posterior](ENSAIO_RECUPERACAO_SEPARADA_LOCAL.md) usou duas instâncias
  PostgreSQL distintas e conferiu cópias fictícias de âncora, configuração e
  arquivo. Tudo estava no mesmo host; independência física, permissões de
  arquivos e recuperação integral continuam pendentes.

## Prioridade 2 — Capacidade e disponibilidade

- Investigue as jornadas incompletas e a latência com rodadas repetidas, ordem de
  configurações alternada, métricas agregadas e limites de CPU conferidos durante
  a execução. Não reduza MFA ou hashing para fabricar resultado. Preserve dados
  pessoais e credenciais fora dos registros publicados.
- No ensaio instrumentado com uma CPU, 95 de 100 jornadas concluíram; com duas
  CPUs configuradas, 100 concluíram em outra rodada e o P95 foi 36,938 s. São
  amostras pequenas em host compartilhado, não dimensionamento ou prova da causa.
  Consulte [ensaio de carga](ENSAIO_CARGA_ALETHION_2026-12-26.md).

## Prioridade 3 — Modelos, 3D e comunicação

- Inspecione no navegador Aurora normal, Aurora conturbada e um cenário novo,
  além de MGM: controles, eixo, moeda, limites, fallback e ponto explorado. Os
  testes automatizados são úteis, mas não comprovam visualização em cada navegador.
- Revise premissas, versões, datas e fontes dos modelos e PDFs; distingua dado
  público, estimativa e hipótese. Backtest com histórico adequado continua
  dependente de dados autorizados e não deve ser afirmado como concluído.
- Conclua revisão de acessibilidade e coerência dos relatórios; cópias exportadas
  são geradas novamente e devem ser preservadas pelo usuário.

## Prioridade 4 — Entrada e rastreabilidade

- Verifique os formatos ainda sem exemplos públicos licenciados ou dados reais
  autorizados. As fixtures OpenVAS e Nessus de DefectDojo exercitam observações;
  não comprovam compatibilidade com todas as versões nem com o servidor real.
- Preserve a revisão humana de aliases GHSA–CVE e o escopo do arquivo e do
  pacote. Não transforme referências ou hashes em prova de equivalência ou origem.
  Consulte [contratos](CONTRATOS_IMPORTACAO_HUB.md).

## Prioridade 5 — Fechamento da candidata

- Confira o CI do commit exato no GitHub. Depois das alterações restantes,
  execute suíte relevante nos bancos suportados, testes JavaScript, lint,
  migrações, build e percurso integrado em instalação descartável. Registre
  falhas, testes ignorados, comandos, versões e limitações.
- Verifique a documentação de instalação, `.env`, endereços, SMTP e retorno em
  ambiente descartável. Prepare uma candidata de release e publique apenas na
  branch acordada; não faça merge automático nem apague dados do servidor.
- Micro-otimizações devem seguir medição, preservar resultados e ter teste de
  regressão. Não são substituto para resolver disponibilidade ou recuperação.

## Adiado por instrução do usuário

Homologação no servidor universitário, carga representativa nesse ambiente,
conectores reais e avaliação com usuários aguardam acesso e participantes.
Multiempresa na mesma instalação não está implementada; sua necessidade e
isolamento exigem decisão e projeto próprios antes de anunciar suporte.

## Ao retomar

1. Leia este roteiro e o [plano completo](PLANO_CONCLUSAO_ALETHION.md); execute
   `git status --short --branch` e `git log -5 --oneline`, confira o remoto e CI.
2. Não sobrescreva alterações existentes. Trabalhe por entregas pequenas,
   documente o escopo e rode testes pertinentes em ambientes descartáveis.
3. Após cada etapa, revise o resultado, faça commit descritivo e publique na
   branch de trabalho; informe resultados pendentes ou falhas sem presumir sucesso.
