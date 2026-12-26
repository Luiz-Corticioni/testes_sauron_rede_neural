# Plano de conclusão do Alethion

**Atualizado:** 24/12/2026. **Base:** branch `evolucao-rastreabilidade-contexto`,
commit `5c284c5`, antes da publicação deste plano. Esta é a fila de trabalho
para as próximas etapas; não declara que elas já foram concluídas.

O objetivo é entregar um hub utilizável para **uma organização por instalação**:
inventário, fontes, evidências, decisões, serviços, grafos, cenários financeiros
e comunicação devem formar uma jornada verificável. As áreas são módulos de uma
aplicação Django, não serviços independentes. A revisão específica de ataques e
login foi colocada de lado pelo solicitante e não é etapa ativa deste plano.

Uma entrega operacional só poderá ser declarada concluída após validação no
ambiente de destino e avaliação com pessoas. Essas atividades continuam adiadas
até haver acesso à universidade e participantes. Multiempresa exige implementação
e validação próprias; sua definição arquitetural não é funcionalidade pronta.
O plano reúne as pendências identificadas, mas novos problemas podem surgir.

Para continuidade após interrupção, consulte a [retomada priorizada](RETOMADA_PRIORIZADA_ALETHION.md),
que destaca recuperação, capacidade, modelos e critérios de fechamento.

## Base já existente

- Há áreas nomeadas, percursos e transferências pontuais de contexto entre ativo,
  scanner, serviço, fila e cadastro financeiro. Seleções e premissas exigem
  confirmação. Veja [arquitetura](ARQUITETURA_HUB_MODULOS.md).
- Existem importações offline delimitadas de Trivy, OSV-Scanner e Grype,
  SBOM/VEX, observações e perfil Wazuh; o produto não executa esses scanners
  automaticamente nem garante compatibilidade com todas as versões.
- Há fila consultiva, investigações, grafos, simulações e relatórios. Evidência,
  identidade, decisões e impacto declarado têm limites explícitos.
- No ensaio de 22/12 passaram 1.041 testes em SQLite, com 23 ignorados, e 1.043
  em PostgreSQL, com 5 ignorados, em commits diferentes. Veja o
  [relatório](ENSAIO_HUB_INTEGRACAO_2026-12-22.md); não é homologação de produção.
- Em uma rajada sintética de 100 acessos houve nove falhas de MFA e latência
  elevada; outras rajadas tiveram resultados distintos. A causa de cada falha e
  a capacidade de produção não estão estabelecidas. Veja [carga](ENSAIO_CARGA_VARIAVEL_2026-12-22.md).

## Regras de execução

1. Trabalhar em ordem, dividindo etapas grandes em alterações pequenas. Antes
   de editar, conferir branch, alterações locais, código e testes da área.
2. Para cada entrega, implementar, rever criticamente, testar comportamento e
   limites, documentar o resultado e corrigir falhas. Defeitos reproduzidos
   devem gerar regressões úteis; testes ignorados devem ser identificados.
3. Testar persistência e consultas nos dois bancos descartáveis quando ambos
   forem suportados. Não usar bases reais para ensaios nem afirmar paridade
   geral a partir de um teste parcial.
4. Após cada **grande etapa concluída**, conferir `git status` e a branch remota,
   fazer commits descritivos e executar `git push` para a branch de trabalho.
   `git pull` recebe mudanças; não publica. Não usar `--force` nem sobrescrever
   trabalho remoto; integrar divergências com cuidado.
5. Conferir CI e artefatos do commit exato; registrar sucesso, falha, execução
   pendente e testes ignorados. Não repetir ensaios caros sem alteração ou dúvida
   que justifique. Atualizar este plano com evidências e próximos passos.
6. Economizar tokens: ler primeiro os arquivos e testes da etapa, fazer buscas
   direcionadas e agrupar leituras independentes. Usar modelo local em tarefas
   adequadas apenas se disponível, sem enviar segredos, e validar suas sugestões.
   Consultar fontes atuais quando a etapa exigir formato, versão ou dado externo.

## Etapa 1 — Jornada integrada e contexto

**Prioridade:** essencial. **Concluída no recorte local testado; avaliação real adiada.**

- [x] Percorrer ativo → evidência → revisão → incidência → fila → serviço →
  análise, na ida e na volta; identificar pesquisas repetidas e contexto perdido.
- [x] Passar somente identificadores necessários, com sugestões editáveis,
  confirmação e comportamento claro para dados ausentes, alterados ou inacessíveis.
- [x] Consolidar resumos da ficha do ativo e do serviço, respeitando permissões,
  datas, limitações e indicação de listas truncadas ou históricas.
- [x] Testar jornadas por perfis sintéticos, incluindo prévia, retorno, contexto
  alterado, autorização e ausência de gravação em GET.

**Aceite:** jornada reproduzível sem associação indevida, criação automática de
decisões ou links inacessíveis; pontos não transportados são informados.
**Arquivos:** `inventario/hub/`, `inventario/web/views_*`,
`tests/test_hub_jornada_vertical.py`, [fluxo](FLUXO_EVIDENCIA_DECISAO.md).

**Resultado local:** investigação retorna à incidência exata na fila e abre o
histórico do achado vinculado; o filtro anterior de serviço não acompanha esse
retorno e é informado na tela. A jornada sintética exercita importação, prévia,
decisão humana, investigação e fila; gerente, operador e auditor foram testados
com suas permissões. A validação com usuários e dados autorizados ainda falta.

## Etapa 2 — Identidade e importações

**Prioridade:** essencial. **Pode avançar com fixtures autorizadas ou sintéticas.**

- [x] Inventariar contratos efetivos de Trivy, OSV, Grype, SBOM/VEX e
  observações: versões, campos, origem, comparação e formatos não suportados.
  Corrigir guias atuais divergentes sem reescrever relatórios históricos.
- [x] Ampliar testes de PURL, ecossistema, versão, duplicatas, aliases, alvo,
  CPE e vínculos ativo/componente/CVE. Preservar revisão humana e distinguir
  comparação textual de equivalência semântica.
- [x] Mostrar estados ambíguos, arquivos inválidos, recortes limitados e dados
  históricos ausentes; verificar idempotência e reimportação suportadas.
- [ ] Preparar fixtures públicas fixadas ou arquivos reais autorizados para
  perfis sem exemplo, registrando versão, proveniência e limitações.

**Aceite:** perfis anunciados com contrato e testes de sucesso/rejeição; fixtures
indisponíveis permanecem pendentes. **Arquivos:** `contrato_scanner.py`,
`scanner*.py`, `identidade_scanner.py`, [identidade](IDENTIDADE_COMPONENTES_SCANNER.md).

**Resultado local parcial:** [matriz dos contratos](CONTRATOS_IMPORTACAO_HUB.md)
e exemplos públicos fixados de OSV e Grype, com hash e licença, adicionados aos
testes. A identidade rejeita metadados de PURL inválidos e a reimportação de
bytes idênticos reconcilia dados divergentes da versão atual com auditoria e
rollback. Os três perfis foram exercitados, assim como a separação por arquivo.
Uma versão cadastrada divergente da PURL impede afirmar igualdade e invalida
o contexto anterior de decisão.
Uma fixture oficial Trivy com origem e hash fixados também cobre prévia,
confirmação e reimportação; 15 testes passaram em cada banco descartável.
Um exemplo público CycloneDX 1.6 é recusado sem gravação por referenciar uma
origem de dependência ausente; outro, do Syft, cobre o caso positivo com um
componente e nenhum achado.
Outra SBOM pública 1.6 contém GHSA com referências a CVE. O importador preserva
GHSA e PYSEC como declarações consultáveis por documento e componente, sem
gerar incidências ou presumir equivalência com CVEs. Trivy, Grype e OSV preservam GHSA
por arquivo confirmado e oferecem consulta paginada; arquivos antigos exigem
reenvio para coleta. Um índice por item de SBOM permite consultar GHSA/PYSEC e
as CVEs referenciadas sem presumir equivalência; documentos anteriores à migração
exigem indexação explícita. Uma revisão humana com justificativa e histórico
permite avaliar CVEs citadas em avisos GHSA de SBOM sem alterar incidências.
Índice e revisão de aliases de scanners têm suporte delimitado para pares OSV,
relações Grype e IDs de fornecedor Trivy; os perfis diferem nos dados que retêm
por arquivo. Esses pares continuam sujeitos à revisão humana, não são vínculos
automáticos nem cobrem todos os formatos e versões dos scanners.
Em bancos SQLite e PostgreSQL descartáveis, um ensaio reverteu o esquema para
`0066`, inseriu um alias fictício, gerou backup e aplicou `0067`: identificadores
e chave foram preservados e o novo campo de alvo ficou vazio. Esse ensaio não
substitui backup, atualização e restauração na instalação real.
O perfil OSV `/5` preserva pares GHSA–CVE declarados no mesmo registro, sem
vincular identificadores de registros distintos. O reenvio dos bytes originais
atualiza o perfil anterior; avisos `/4` continuam visíveis. Em ensaio local,
59 testes de OSV e identidade passaram em PostgreSQL e SQLite, com dois testes
específicos de PostgreSQL ignorados no SQLite. Os pares OSV agora têm índice e
revisão por arquivo e pacote, com contexto dos metadados; arquivos anteriores
ao perfil `/5` exigem reenvio. O arquivo original não fica armazenado.
Um exemplo público CycloneDX 1.5 e um OpenVEX com PURLs exatas cobrem prévia e
importação; outro exemplo OpenVEX com subcomponentes é recusado explicitamente,
pois esse perfil não é suportado. Faltam exemplos públicos ou arquivos reais
autorizados para outros perfis. Esses testes não demonstram compatibilidade
universal ou homologação externa.
Uma fixture pública de OpenVAS do DefectDojo, fixada por commit e hash com
licença incluída, contém uma linha com 93 CVEs. Prévia, importação e repetição
foram verificadas sem modificar incidências. Passaram 29 testes de observações
em cada banco descartável. O exemplo não substitui exportações reais autorizadas
nem demonstra compatibilidade com todas as versões ou formatos de OpenVAS.
Uma fixture Nessus do mesmo projeto, também fixada com hash e licença, cobre
cinco achados em dois alvos de exemplo e os campos minimizados do perfil.
Prévia, importação e repetição não alteraram incidências; os 30 testes de
observações passaram nos dois bancos descartáveis. A fixture não substitui uma
exportação autorizada nem demonstra compatibilidade geral com Nessus.

## Etapa 3 — Fontes e conectores

**Prioridade:** essencial para recursos anunciados. **Conexões reais dependem de ambiente.**

- [x] Revisar catálogo e diagnóstico: formato, configuração, última execução
  conhecida, falha ou desconhecido e caminho para nova prévia. Configuração
  habilitada não comprova conectividade ou saúde.
- [x] Consolidar limites, origem, retenção e reenvio de importações existentes,
  inclusive observações Wazuh offline.
- [x] Testar Jira/GLPI com servidores simulados, inclusive falhas, repetição e
  resultados incertos; não enviar a serviços reais sem configuração autorizada.
- [ ] Só adicionar outro conector com caso de uso, contrato e fonte de testes;
  a homologação com fornecedor continua separada.

**Aceite:** distinguir sucesso, rejeição, incerteza e ausência de informação,
sem reenvio automático não confirmado. **Arquivos:** `views_hub.py`,
`observacoes.py`, `tickets.py`, [Wazuh](IMPORTACAO_WAZUH.md).

**Resultado local parcial:** o catálogo resume eventos auditados por fluxo,
com restrição por permissões e sem tratá-los como estado de saúde; Jira e GLPI
foram exercitados com servidor simulado e testes de resultado incerto; a última
tentativa registrada de cada provedor pode ser consultada por pessoa autorizada.
Passaram 33 testes de catálogo e chamados e 38 de observações/retenção em cada
banco. Veja [fontes e conectores](FONTES_CONECTORES_HUB.md). Nenhum conector novo
foi adicionado; exemplos externos restantes e homologação real seguem pendentes.

## Etapa 4 — Modelos, comparações e 3D

**Prioridade:** essencial para resultados interpretáveis. **Pode avançar localmente.**

- [ ] Verificar Monte Carlo e 3D com Aurora normal/conturbada e cenários novos,
  sem amarrar cálculo ou gráfico a uma empresa específica.
- [ ] Testar dados ausentes, entradas inválidas, unidades, eixos, amostras,
  semente, percentis, faixas e custos; não recalcular a simulação por mudar
  apenas câmera ou ponto explorado.
- [ ] Consolidar comparação e sensibilidade com premissas, versão, ambiente,
  origem e qualidade declarada. Não apresentar P95 como máximo, EPSS como
  probabilidade de perda da empresa ou hipótese como previsão.
- [ ] Conferir no caso MGM fontes, datas, moeda e números públicos, distinguindo
  estimativas; manter documentos e página consistentes.
- [ ] Executar backtest com histórico adequado quando autorizado; até então
  preservar os resultados sintéticos e públicos com seus limites.

**Aceite:** testes matemáticos e de interface cobrem cenários genéricos e
ausências; calibração e validação independente não são presumidas. **Arquivos:**
`montecarlo*.py`, `cenario_financeiro.py`, [comparador](COMPARADOR_RISCO_E_PENDENCIAS.md),
[backtest](PROTOCOLO_BACKTEST_FILA_ATUAL.md).

**Resultado local parcial:** a preparação da faixa visual recusa limiar não
finito e amostra inválida, sem modificar as amostras recebidas. Ensaios cobrem
percentis, moeda, extremos, reprodução e uma entrada genérica, além dos cenários
Aurora; testes JavaScript cobrem seleção, distribuição, controles e conservação
das amostras. Uma inspeção local em navegador, com SQLite e dados fictícios,
exercitou Aurora conturbada e MGM, redução, câmera e restauração; corrigiu-se o
eixo zero da distribuição para respeitar a moeda do cenário. Faltam a revisão
completa das premissas e fontes, inspeção visual dos demais cenários e backtest
com histórico adequado; esses testes não demonstram calibração.

Na base `5aa2ae0`, os módulos de Monte Carlo, integração, cenários Aurora e
MGM executaram 38 testes em Windows/SQLite e 38 em PostgreSQL 16 descartável;
seis scripts JavaScript para busca, dashboard, controles 3D, interação e WebGL
também passaram. O PostgreSQL de teste usou conexão local sem TLS. São testes
automatizados e não substituem inspeção visual, calibração ou dados autorizados.

O painel 3D do inventário agora só é exibido como atualizado quando o
componente gráfico valida a estrutura e conclui o desenho; sem confirmação,
fica oculto com aviso, enquanto os indicadores continuam acessíveis. Os testes
JavaScript cobrem dados inválidos, renderizador ausente, controles antes de dados
e recuperação após nova resposta. Em navegador local com SQLite fictício, a
árvore acessível confirmou o cálculo Aurora conturbada, redução de 50%, câmera
de topo e retorno, além da redução e retorno em MGM. A captura do navegador
retornou imagem preta, portanto não houve inspeção visual confiável do desenho.
Após essa passagem, foram acrescentadas verificações dos extremos dos eixos e
da ordem dos percentis, cobertas pelos testes JavaScript, sem nova inspeção no
navegador.
Passaram seis scripts JavaScript e 38 testes Django dirigidos em SQLite; a
verificação PostgreSQL desta alteração depende do CI, pois o Docker local estava
indisponível. Isso não valida aparência, calibração nem outros navegadores.

O núcleo agora recusa explicitamente mapas de probabilidades ou sorteios com
tipo ou chave inválidos e IDs de incidência vazios, em vez de propagar exceções
internas. Foram executados 41 testes do núcleo, modelo v2, integração e cenários
Aurora em cada banco descartável; todos passaram. A mudança valida entradas,
sem alterar a regra matemática de cenários válidos.

O núcleo de afetação condicional também valida diretamente a lista de serviços,
as chances, os custos finitos e os limites agregados, incluindo chamadas fora
do formulário. Os limites monetários são comparados com `Decimal`; o sorteio e
o cálculo das entradas válidas permanecem os mesmos. Isso não calibra o modelo.
Passaram 57 testes financeiros e de Monte Carlo em cada banco descartável; o
novo teste dirigido também passou no Windows com SQLite.

Em 25/12/2026, nova conferência das divulgações da [MGM à SEC em 2023](https://www.sec.gov/Archives/edgar/data/789570/000119312523251667/d461062d8k.htm)
e [2025](https://www.sec.gov/Archives/edgar/data/789570/000078957025000074/mgm-20250930.htm),
da [Clorox](https://investors.thecloroxcompany.com/news/news-details/2025/Clorox-Reports-Q4-and-FY25-Results-Provides-FY26-Outlook/)
e da [UnitedHealth](https://www.unitedhealthgroup.com/content/dam/UHG/PDF/investors/2024/UNH-Q4-2024-Form-10-K.pdf)
confirmou as rubricas principais apresentadas na página. A extração textual dos
dois PDFs confirmou a distinção entre o impacto estimado no EBITDAR, despesas e
acordo, e entre valores públicos e hipóteses da simulação. Não foi refeita a
revisão visual de todas as páginas nem verificada cada afirmação ou referência;
os PDFs estáticos ainda usam o nome anterior, indicado agora na interface.

## Etapa 5 — Relatórios e comunicação

**Prioridade:** essencial. **Depende das etapas 1–4.**

- [ ] Conferir que relatórios técnico e executivo usam recorte, fontes, datas,
  permissões e contexto coerentes com suas telas de origem.
- [ ] Identificar dados ausentes, itens truncados, hipóteses e versões; testar
  exportação, reabertura e registros incompletos ou modificados.
- [ ] Preparar explicações para público técnico e de negócio com exemplos
  sintéticos; revisar legibilidade, teclado e contraste.

**Aceite:** dados e limites verificáveis em testes funcionais; interpretação
por pessoas permanece para a etapa 10. **Arquivos:** `relatorio_tecnico.py`,
`visao_executiva.py` e templates.

**Resultado local parcial:** a tela e a exportação distinguem uma execução
existente com resultado financeiro inválido da ausência de execução. Há teste
do limite e do total auditado no relatório técnico. Permanecem a revisão de
acessibilidade, a reabertura e comparação de outros registros e a avaliação com
pessoas; um teste automatizado não valida a interpretação do relatório.

A página e o HTML executivo agora informam que o download consulta os dados
novamente, pode diferir da tela e pode refletir alterações durante a geração.
O sistema audita o hash, mas não guarda o HTML; a preservação da cópia cabe ao
usuário. Um teste altera uma decisão entre tela e exportação e confere o novo
valor e o hash. Os 14 testes dirigidos de relatórios passaram em Windows com
SQLite e PostgreSQL 16 descartável. A primeira tentativa PostgreSQL não iniciou
os testes porque o servidor local não oferecia o TLS exigido por padrão; a
repetição usou `sslmode=disable` somente na conexão local descartável. Isso não
valida configuração TLS nem consistência de consultas concorrentes em produção.
O relatório técnico e sua tela também explicam essas limitações. Em teste, uma
cópia HTML é gravada e reaberta após alterar o nome de um ativo: o conteúdo
anterior e seu hash auditado permanecem iguais, e uma nova exportação reflete a
alteração com outro hash. Os 15 testes dirigidos passaram nos dois bancos
descartáveis; isso não garante armazenamento nem autentica a cópia por si só.

Resultados históricos com inteiros grandes demais para conversão numérica são
marcados como inválidos na visão e na exportação, em vez de interromper a página.
O caso de regressão e os relatórios técnico e executivo passaram em 13 testes em
cada banco descartável.

O seletor da visão executiva mantém uma execução antiga selecionada mesmo fora
das 30 mais recentes, para que a atualização e a exportação não mudem o recorte
silenciosamente. Um teste abre e exporta uma execução após a criação de 30
outras e confere a auditoria; os 12 testes dirigidos de relatórios passaram em
SQLite e PostgreSQL descartáveis. A revisão de acessibilidade e de outros
registros permanece pendente.

## Etapa 6 — PostgreSQL, operação e capacidade

**Prioridade:** essencial para implantação. **Ensaios locais podem começar agora.**

- [ ] Documentar Compose PostgreSQL recomendado e finalidade dos demais;
  testar build, migrações, inicialização, healthchecks, agendador, reinício,
  volumes e terminal em ambiente descartável.
- [ ] Exercitar backup, restauração e retorno em cópias; identificar dados,
  arquivos e chaves necessários. Não limpar ou migrar uma instalação real.
- [ ] Investigar latência e retornos de MFA sob carga: definir critério e perfil
  de máquina, repetir cargas graduais, registrar recursos/erros e comparar
  configurações sem reduzir controles para fabricar resultado.
- [ ] Medir jornadas e concorrência com dados sintéticos representativos;
  documentar gargalos sem extrapolar para a universidade.
- [ ] Revisar `.env`, SMTP, endereço de rede, atualização e recuperação, sem
  expor segredos; validar comandos em instalação descartável.

**Aceite:** procedimento local reproduzível e limitações registradas; produção
aguarda etapa 10. **Arquivos:** `compose.postgres.yaml`, `scripts/carga_compose/`,
[banco](BANCO_BACKUP_RECUPERACAO.md), [retorno](PLANO_TROCA_ROLLBACK_POSTGRESQL.md).

**Resultado local parcial:** imagem construída e instalação PostgreSQL
descartável iniciada com preparação, migrações, healthchecks e HTTP local
verificados. Um heartbeat expirado foi encontrado em projeto antigo, sem causa
determinada. Veja [ensaio Compose](ENSAIO_COMPOSE_POSTGRES_2026-12-24.md).
Restauração lógica foi exercitada separadamente com dados sintéticos. Continuam
pendentes a recuperação integral com arquivos e chaves, capacidade e
a homologação externa.

O [ensaio TCP posterior](ENSAIO_COMPOSE_TCP_2026-12-25.md) mudou a verificação
de disponibilidade do banco para TCP e exercitou inicialização, reinício,
persistência de registro fictício e volume compartilhado em projeto descartável.
Continuam pendentes recuperação integral, capacidade e validação externa.

O [ensaio Compose de 26/12](ENSAIO_COMPOSE_ALIASES_2026-12-26.md) construiu o
commit `295a40a`, aplicou as migrações de aliases e verificou saúde HTTP e dos
serviços em instalação descartável. Um segundo ensaio confirmou a persistência
de um alias e uma revisão fictícios após reiniciar os serviços, além do volume
compartilhado. A restauração integral e as demais limitações permanecem.
Outro ensaio restaurou um backup cifrado versionado em banco PostgreSQL vazio e
conferiu alias, revisão e cópia local de um arquivo fictício. Como os bancos e a
cópia estavam no mesmo host, recuperação integral e independência de backups
continuam pendentes.
Um teste automatizado posterior verificou a cópia de uma âncora externa após
restauração PostgreSQL: cópia válida passou; âncora ausente ou adulterada foi
recusada quando obrigatória. Cinco testes do módulo passaram em PostgreSQL;
três passaram e dois foram ignorados em SQLite. O teste não demonstra recuperação
de arquivos, configuração ou chaves em armazenamento independente. Consulte
[restauração](ENSAIO_RESTAURACAO_POSTGRESQL.md).
Na tela de auditoria, o resultado distingue elo rompido de falha ou ausência de
âncora e esclarece que uma âncora local válida pode cobrir somente um prefixo.
Sete testes Django de auditoria passaram em SQLite e um teste JavaScript cobre os
estados, falha de conexão e reativação do botão; a verificação em PostgreSQL e
o CI do commit correspondente devem ser conferidos separadamente.
Um [ensaio separado](ENSAIO_RECUPERACAO_SEPARADA_LOCAL.md) restaurou o backup
em outro contêiner PostgreSQL após remover a origem fictícia, conferindo âncora,
arquivo, configuração de teste, usuário, permissão e TOTP. Origem, cópia e
destino estavam no mesmo host; independência física, permissões de arquivo e
recuperação integral continuam pendentes.

O [ensaio de carga de 26/12](ENSAIO_CARGA_ALETHION_2026-12-26.md) executou
duas sequências sintéticas em Compose descartável. As 100 jornadas simultâneas
concluíram nas duas rajadas, com P95 acima de 75 segundos. A causa da espera,
a capacidade sustentada e a comparação controlada de configurações continuam
pendentes; o resultado não representa a universidade.
Uma rodada posterior instrumentada concluiu 95 de 100 jornadas, com cinco
retornos ao MFA após dois ou mais períodos até a resposta. A maior parte do P95
de algumas requisições ocorreu fora do tempo registrado pelo worker, sem localizar
a espera ou provar a causa dos retornos. Veja o mesmo relatório de carga.
Uma comparação exploratória configurou duas CPUs para a web em outro ambiente
descartável: 100 jornadas concluíram e o P95 foi 36,938 s. Há apenas uma rodada
instrumentada por configuração; a causa e o dimensionamento permanecem abertos.

## Etapa 7 — Interface, marca e documentação

**Prioridade:** essencial. **Pode avançar em paralelo quando independente.**

- [ ] Revisar navegação e nomes Skopos, Atlas, Lumen, Krisis, Mneme, Nexus,
  Tyche, Praxis, Logos, Lab e Core, preservando funcionalidades.
- [ ] Identificar textos legados visíveis de Sauron; preservar variáveis,
  caminhos e compatibilidade necessários à atualização.
- [ ] Consolidar README, índice e manual: instalação, menus, jornada, operação,
  limites, recuperação e apresentação. Conferir links e comandos alterados.
- [ ] Preparar demonstração Aurora, cenário alternativo e MGM com dados
  fictícios identificados e referências públicas quando aplicável.

**Aceite:** guias executáveis em ambiente limpo, com documentos atuais
distintos de relatórios históricos. **Arquivos:** `README.md`, `docs/README.md`,
`GUIA_MODULOS_ALETHION.md`, templates.

**Resultado local parcial:** os relatórios técnico e executivo exportados,
títulos e textos revisados em 75 templates exibem Alethion. A referência ao
nome anterior foi mantida na explicação dos PDFs históricos. Os 115 templates
compilaram e 42 testes de interface, relatórios e MGM passaram no Windows e no
Linux com SQLite. Mensagens geradas pelo código, CLI e outros documentos ainda
precisam de revisão; identificadores técnicos e formatos históricos preservam
o nome legado para compatibilidade.
Também foram atualizadas duas orientações web geradas pelo código; 25 testes de
comparação CVSS e interface passaram em Windows/SQLite. O valor `servico` da API
de saúde e os textos de integrações externas não foram alterados nesta etapa.
Dois títulos visíveis em maiúsculas, no Monte Carlo e no estudo MGM, também
foram atualizados para Alethion. Vinte e cinco testes dirigidos passaram em
Windows/SQLite; a menção histórica aos PDFs foi preservada.

## Etapa 8 — Fechamento técnico e publicação

**Prioridade:** essencial. **Depende das etapas 1–7.**

Na base `bc6b50b`, a suíte Django local no Windows/SQLite executou 1.112
testes, com 24 ignorados e nenhuma falha; passaram também `check`,
`makemigrations --check --dry-run`, Ruff e os 17 scripts JavaScript `testar_*.cjs`.
No [CI dessa base](https://github.com/Luiz-Corticioni/testes_sauron_rede_neural/actions/runs/51962184615),
as validações Windows, Ubuntu e PostgreSQL passaram; o job de imagem ainda estava
em execução ao registrar este resultado. O Docker local estava indisponível.
Este ensaio não substitui a verificação do CI da versão final, nem recuperação
independente, ensaio de carga representativa ou homologação externa.

**Correção local de CI Windows:** a suíte reproduziu `WinError 32` ao limpar
SQLite restaurado: o contexto de `sqlite3.connect()` encerra a transação, mas
não fecha a conexão. Os testes de leitura de backups passaram a fechá-la
explicitamente; nove ensaios de backup passaram no Windows com dependências do
projeto. O mesmo recorte passou em PostgreSQL descartável com dois casos
ignorados por exigirem SQLite. A suíte Django completa passou localmente no
Windows: 1.103 testes, 24 ignorados. Antes da correção, a mesma suíte apresentou
dois erros de limpeza de arquivos. O CI do commit corrigido ainda deve ser
conferido; o log remoto anterior não pôde ser lido sem autenticação.
Na matriz do CI, `fail-fast: false` permite que Ubuntu e Windows terminem
independentemente; uma falha continua impedindo o job de imagem dependente.

- [ ] Executar verificações completas relevantes nos dois bancos, interface e
  JavaScript, lint, migrações e build/execução Docker; registrar omissões.
- [ ] Reexecutar jornada integrada e perfis na candidata; registrar commit,
  comandos, ambiente e resultados, inclusive falhas.
- [ ] Conferir CI e artefatos do commit exato, documentação e árvore limpa;
  corrigir regressões antes de considerar a versão candidata.
- [ ] Publicar na branch de destino acordada. Não presumir que a evolução já
  está na `main`; preparar instruções de atualização e retorno antes da implantação.

**Aceite:** evidências reproduzíveis sustentam o escopo entregue e mostram
pendências externas. Testes não garantem ausência de defeitos.

## Etapa 9 — Multiempresa e comparação entre organizações

**Prioridade:** expansão solicitada; não é requisito para uma instalação por
organização. **Definir requisitos antes de escolher arquitetura.**

- [ ] Decidir entre instalações independentes e várias organizações na mesma
  instalação, considerando operação, acesso, recuperação e custos.
- [ ] Se compartilhamento for necessário, implementar organizações e vínculos,
  migração dos registros e escopo em módulos, arquivos, filas, caches, tarefas,
  relatórios, backups e APIs.
- [ ] Comparar organizações apenas sobre conjuntos autorizados, com períodos,
  unidades, premissas e dados ausentes explícitos.
- [ ] Testar duas organizações sintéticas ponta a ponta, incluindo relações,
  histórico, exportação, restauração e troca de contexto.

**Aceite:** critérios do [contrato](CONTRATO_ORGANIZACOES_HUB.md) demonstrados.
Até lá, não anunciar multiempresa ou comparação isolada como implementadas.

## Etapa 10 — Homologação e avaliação com usuários

**Estado:** adiada a pedido do usuário; não bloqueia o trabalho local.

- [ ] Com acesso autorizado, validar implantação, migrações, acesso externo,
  SMTP, tarefas, backup, restauração e retorno no servidor universitário.
- [ ] Executar carga representativa sem afetar terceiros e registrar limites.
- [ ] Aplicar o [protocolo com participantes](PROTOCOLO_AVALIACAO_USUARIOS_HUB.md),
  registrar dificuldades e repetir após as correções.
- [ ] Homologar conectores e relatórios reais apenas com dados e contas
  autorizados; documentar o que foi e o que não foi verificado.

**Aceite:** responsáveis confirmam operação e uso, falhas relevantes são
tratadas e limitações remanescentes ficam registradas.

## Registro inicial

| Etapa | Estado | Próxima ação |
|---|---|---|
| 1. Jornada | Concluída no recorte local testado | Avaliar com usuários na etapa 10. |
| 2. Identidade | Parcial | Conciliar contratos, testes e fixtures faltantes. |
| 3. Conectores | Parcial | Revisar estados e testes offline. |
| 4. Modelos e 3D | Parcial | Validar cenários genéricos e limites. |
| 5. Relatórios | Parcial | Comparar recortes, premissas e exportações. |
| 6. Operação e capacidade | Parcial | Investigar a latência em carga sintética. |
| 7. Interface e documentação | Parcial | Identificar inconsistências visíveis. |
| 8. Fechamento | Pendente | Executar na versão candidata. |
| 9. Multiempresa | Contrato proposto; não implementada | Definir necessidade e desenho. |
| 10. Servidor e usuários | Adiada | Aguardar acesso e participantes. |
