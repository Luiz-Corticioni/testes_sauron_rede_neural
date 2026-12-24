# Roadmap e limitações do Sauron

Atualizado em 14/12/2026 na branch de evolução do comparador. Este documento distingue código
presente de validação real; relatórios históricos preservam seus resultados de
teste e não certificam versões posteriores.

Para a sequência executável e os critérios de aceite, consulte o
[plano de conclusão do Alethion](PLANO_CONCLUSAO_ALETHION.md).

| Área | Estado e próximos passos |
|---|---|
| Fundamentos | Cadastro demonstrativo, paginação de risco, credenciais de leitura e licença Apache 2.0 existentes. Um ensaio WSGI com banco temporário e cálculo real foi realizado em 10 mil e 100 mil ativos; não mede TCP, TLS ou concorrência. Existe [ensaio de restauração direta em PostgreSQL descartável](ENSAIO_RESTAURACAO_POSTGRESQL.md), sem SQLite intermediário; recuperação operacional em produção ainda não foi homologada. A publicação do backup verifica os bytes e evita sobrescrita ou arquivo final parcialmente escrito; não substitui restauração nem garante persistência em falha de energia. |
| Qualidade | Há componentes por ativo, serviço, cenário e recortes principais de risco, com dados ausentes explícitos. O [painel de fontes](PAINEL_CONFIABILIDADE_FONTES.md) diferencia o diagnóstico global do recorte da fila e do serviço. O grafo relaciona destinos exibidos a serviços de perímetros declarados, sem atestar impacto. Ainda faltam alguns laboratórios e registro de validação independente de premissas. |
| Priorização | A fila consultiva tem [limiares versionados](POLITICA_FILA.md) para EPSS e CVSS; mantém ordem fixa e exige observação EPSS recente e coerente. A última avaliação SSVC e a decisão de scanner são exibidas como histórico, sujeitas a permissões e à revisão do contexto, sem alterar a ordem. A decomposição usa o cálculo real; EPSS, SSVC e criticidade do serviço não integram a fórmula de risco atual. Uma política nova precisa explicar hipóteses e não atribuir probabilidades arbitrárias. |
| Monte Carlo v2 | Há fatores declarados, cenários, correlação e ajuste de custos. O ajuste é heurístico e exige revisão independente e dados locais representativos; a simulação não é previsão nem FAIR completo. |
| Comparador e sensibilidade | O simulador compara alternativas A/B, permite guardar, baixar e reabrir resultados históricos. A análise financeira inclui [sensibilidade conjunta analítica](SENSIBILIDADE_GLOBAL_FINANCEIRA.md) sob hipóteses específicas. Faltam validação das premissas, dados organizacionais autorizados e confirmação do ambiente de execução completo. Veja [limites e pendências](COMPARADOR_RISCO_E_PENDENCIAS.md). |
| Backtest | O [executor offline da fila atual](PROTOCOLO_BACKTEST_FILA_ATUAL.md) usa SQLite temporário, relógio controlado e fixture sintética, comparada em PostgreSQL em quatro combinações de corte, fuso e limiares. O [experimento EPSS/KEV público](AVALIACAO_PUBLICA_EPSS_KEV.md) não avalia a fila nem demonstra desempenho em empresas. Permanecem histórico adequado, paridade mais ampla e revisão independente. |
| Observações offline | Há perfis delimitados, incluindo [importação Wazuh](IMPORTACAO_WAZUH.md), e retenção configurável de 30 a 180 dias, com padrão de 90. O perfil Wazuh foi testado com dados sintéticos, sem API ou instalação real; cópias em relações, auditoria e backups exigem controle próprio. |
| Investigações | Uma [trilha textual ligada à incidência](INVESTIGACOES.md) registra hipóteses, referências, análises e conclusões humanas. O [fluxo de scanner até decisão](FLUXO_EVIDENCIA_DECISAO.md) vincula revisão, arquivo e incidência a uma decisão humana, sem confirmar automaticamente o tratamento. [PURLs Trivy, OSV e Grype](IDENTIDADE_COMPONENTES_SCANNER.md) são aproveitadas somente nos perfis delimitados; CPE é comparado textualmente entre SBOM e cadastro, sem equivalência semântica geral. A trilha textual não armazena nem verifica anexos e não confirma ataques. |
| Remediação | Comparação Trivy e emissão OpenVEX cobrem recortes específicos. Jira e GLPI vêm desativados e foram testados com simulações; a homologação externa e reconciliação de envios incertos permanecem pendentes. |
| Visão executiva | O relatório usa registros existentes, com faixa de simulações e avisos de limitação. Precisa de avaliação com stakeholders e acessibilidade; não constitui certificação. |
| Entrega | O CI configura testes em SQLite, um trabalho independente com PostgreSQL descartável, SBOM e análise de imagem. O resultado de cada execução e a publicação dos artefatos devem ser verificados no GitHub; regras que tornem verificações obrigatórias dependem da configuração do repositório. Implantação e validação no servidor exigem ambiente autorizado. O catálogo apresenta as [áreas Alethion](GUIA_MODULOS_ALETHION.md), sem separação de serviços ou bancos. |

## Atualizações recentes e limites

- A sensibilidade conjunta registra ambiente observado antes e depois do cálculo;
  o verificador sinaliza ausência ou divergência. Isso não autentica a imagem
  nem preserva as dependências. Análises anteriores não recebem dados novos.
- A simulação financeira de interrupção e suas análises de sensibilidade indicam grupos de proveniência
  declarados e ausentes. A declaração não comprova qualidade ou revisão da fonte.
- A fila sinaliza alterações nos campos básicos e na assinatura da política
  SSVC carregada pelo processo. Uma assinatura ausente ou inválida é indicada
  como não verificada. A comparação completa de uma incidência da página é
  executada somente quando o usuário a solicita; inclui relações, perímetros,
  componentes e VEX, e exibe apenas grupos permitidos ao usuário. A listagem
  normal não executa esse cálculo para todas as linhas. Uma assinatura histórica
  ausente, inválida ou inconsistente com o contexto impede a comparação. A
  conferência é pontual e não é um snapshot transacional; alterações concorrentes
  podem exigir nova verificação. Os hashes não autenticam o registro. A política é mantida em cache
  por processo, portanto uma alteração do arquivo não é percebida até uma nova
  carga do processo. A comparação não autentica a política nem demonstra
  consistência entre workers. Os comparadores não consultam o banco para cada
  item já carregado; isso não equivale a um ensaio de carga da página.

## Limites dos laboratórios

O cenário financeiro aceita proveniência opcional por grupo de premissas;
origem, classificação, confiança, responsável e data são declarações não
verificadas. A tela exibe grupos não informados e a idade da informação, sem
definir vencimento automático. Alterar premissas exige criar um novo cenário;
o registro não é uma validação independente da fonte.
Se um registro armazenado contiver proveniência fora do contrato, a tela
sinaliza a inconsistência sem reproduzir seu conteúdo e o indicador não a
conta como declaração válida. O cálculo segue exigindo validação e não usa os
dados inválidos; a tela informa a falha sem executar a simulação. Isso não
corrige o registro histórico nem autentica a origem. Testes cobrem grupos
incompletos, estrutura inválida, campos desconhecidos e falha controlada na
simulação, análise compartilhada e sensibilidade, inclusive ao tentar exportar
ou guardar resultados.

Euler e contágio são modelos matemáticos exploratórios. O sistema imune produz
sugestões para revisão humana. O módulo de iscas registra e revisa eventos
importados: não instala honeypots públicos nem garante detecção de ataques.
Nenhum deles deve ser interpretado como prova de comprometimento.

## Evolução como hub — estado e critérios

O catálogo oferece percursos de navegação entre evidência, decisões, serviços,
grafo e análise. Os percursos não transportam automaticamente o contexto; a
ficha de ativo oferece separadamente um atalho que o pré-seleciona na importação
de scanner. A pessoa ainda precisa conferir ativo e premissas em cada etapa;
seleção não implica registro ou decisão. A avaliação com usuários continua pendente.
Na revisão do scanner, um link seleciona a incidência por identificador exato na
fila; registros corrigidos ficam fora da fila e uma seleção vazia não comprova
que a incidência não exista.
O [contrato proposto para organizações](CONTRATO_ORGANIZACOES_HUB.md) registra
os limites atuais e critérios para uma futura implementação; não adiciona
multiempresa ao produto.

1. **Base operacional:** [ensaio de Docker, PostgreSQL e restauração](ENSAIO_HUB_FASE1_2026-12-06.md) local concluído; recuperação operacional, TLS e servidor real pendentes.
2. **Fluxo de trabalho:** [importação, comparação e revisão Trivy](FLUXO_HUB_TRIVY.md), com ensaio de dois relatórios reais de laboratório. Faltam dados organizacionais autorizados e avaliação por pessoas.
3. **Contexto de serviços:** a ficha mostra ativos, incidências e até 20 relatórios dos ativos do perímetro, sujeitos às permissões. Relações declaradas não provam impacto.
4. **Análise financeira:** [exportação e histórico de sensibilidade](EXPORTACAO_SENSIBILIDADE.md) guardam premissas, faixas, versões e resultados individuais ou conjuntos. Identificadores locais auxiliam a comparação de ambiente; fontes não são verificadas automaticamente e o ambiente completo não acompanha o arquivo.
5. **Primeiro adaptador externo:** importação Wazuh offline limitada, sem conexão direta. Falta homologar arquivos de instalação real e avaliar a utilidade com operadores.
6. **Avaliação por usuários:** [protocolo preparado](PROTOCOLO_AVALIACAO_USUARIOS_HUB.md); sessões reais ainda não executadas. Registrar achados e repetir testes após correções.
7. **Expansão:** priorizar novos conectores e funcionalidades a partir das necessidades e dificuldades documentadas na avaliação. Não anunciar compatibilidade ou ganhos sem evidência correspondente.

O [ensaio local de 14/12](ENSAIO_FILA_POSTGRES_2026-12-14.md) registra os commits
e resultados recentes das suítes nos dois bancos e da paridade sintética.
O [ensaio de integração do hub de 22/12](ENSAIO_HUB_INTEGRACAO_2026-12-22.md)
registra as jornadas e as suítes completas em SQLite e PostgreSQL descartáveis,
com seus limites e commits correspondentes.

Os testes locais e a construção de imagem reduzem incertezas; não demonstram
ausência de defeitos, segurança completa, nem uso simultâneo em produção.

## Evidências

Consulte os relatórios de [fundamentos](RELATORIO_FASE_0_2026-11-21.md),
[qualidade](RELATORIO_FASE_1_2026-11-21.md), [explicabilidade](RELATORIO_FASE_2_2026-11-21.md),
[Monte Carlo](RELATORIO_FASE_3_2026-11-21.md), [backtest](RELATORIO_BACKTEST.md),
[observações](RELATORIO_FASE_5_2026-11-22.md), [remediação](RELATORIO_FASE_6_2026-11-22.md)
e [visão executiva](RELATORIO_FASE_7_2026-11-24.md). O estado de um serviço
externo, dependência ou implantação pode mudar depois dessas verificações.
