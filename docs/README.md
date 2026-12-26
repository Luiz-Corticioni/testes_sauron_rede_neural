# Documentação do Alethion

[← Voltar ao README](../README.md) · [Manual de uso](GUIA_DE_USO.md)

Este é o ponto de entrada para os documentos do projeto. Os guias de uso ajudam a
executar a versão atual; os relatórios registram decisões, testes e limitações da data
em que foram escritos. Eles não são um certificado de que um servidor está seguro.

O [roadmap atual](ROADMAP_ATUAL.md) reúne o estado das fases, limitações e
próximas validações. Euler, contágio, sistema imune e iscas são recursos de
laboratório ou demonstração e seus resultados não comprovam eventos reais.

O [plano de conclusão](PLANO_CONCLUSAO_ALETHION.md) organiza as próximas
etapas, seus critérios de aceite e as validações adiadas.

[Correções e validações das pendências](RELATORIO_PENDENCIAS_2026-11-24.md).

## Começar e operar

| Necessidade | Documento |
|---|---|
| Consultar diretrizes e regressões de segurança | [Testes de segurança](DIRETRIZES_TESTES_SEGURANCA.md) |
| Entender os nomes e acessos das áreas do hub | [Áreas do Alethion](GUIA_MODULOS_ALETHION.md) |
| Conferir formatos de importação e fixtures verificadas | [Contratos de importação](CONTRATOS_IMPORTACAO_HUB.md) |
| Entender eventos e limites dos conectores | [Fontes e conectores](FONTES_CONECTORES_HUB.md) |
| Conhecer a pesquisa e as pendências do comparador de risco | [Comparador e pendências](COMPARADOR_RISCO_E_PENDENCIAS.md) |
| Entender sensibilidade conjunta e suas hipóteses | [Sensibilidade global financeira](SENSIBILIDADE_GLOBAL_FINANCEIRA.md) |
| Ver o experimento histórico com fontes públicas | [Avaliação pública EPSS e KEV](AVALIACAO_PUBLICA_EPSS_KEV.md) |
| Repetir as medições sintéticas da busca | [Benchmark da busca Monte Carlo](BENCHMARK_BUSCA_MONTECARLO.md) |
| Conferir a validação desta sequência de melhorias | [Validação do comparador em 12/12/2026](VALIDACAO_COMPARADOR_2026-12-12.md) |
| Consultar atualização de segurança do Django | [Django 5.2.20](ATUALIZACAO_DJANGO_2026-12-12.md) |
| Entender a proteção de redirecionamentos das fontes | [Segurança das consultas externas](SEGURANCA_REDIRECIONAMENTO_FONTES.md) |
| Escolher o banco e planejar backup ou recuperação | [Banco, backup e recuperação](BANCO_BACKUP_RECUPERACAO.md) |
| Planejar a troca de SQLite para PostgreSQL com retorno | [Plano de troca e retorno](PLANO_TROCA_ROLLBACK_POSTGRESQL.md) |
| Conferir o ensaio Compose mais recente e seus limites | [Aliases e PostgreSQL em 26/12/2026](ENSAIO_COMPOSE_ALIASES_2026-12-26.md) |
| Examinar a carga sintética e os tempos observados | [Ensaio de carga de 26/12/2026](ENSAIO_CARGA_ALETHION_2026-12-26.md) |
| Consultar a validação histórica de 08/12 | [Validação Alethion de 08/12/2026](VALIDACAO_ALETHION_2026-12-08.md) |
| Consultar os testes locais da revisão anterior | [Validação local de 07/12/2026](VALIDACAO_LOCAL_2026-12-07.md) |
| Preparar apresentação de 30 minutos e responder perguntas técnicas | [Roteiro de apresentação](ROTEIRO_APRESENTACAO.md) |
| Repetir o ensaio de backup em PostgreSQL descartável | [Restauração PostgreSQL](ENSAIO_RESTAURACAO_POSTGRESQL.md) |
| Consultar o ensaio Compose PostgreSQL anterior | [Ensaio de 24/12/2026](ENSAIO_COMPOSE_POSTGRES_2026-12-24.md) |
| Consultar evidências históricas da entrega de 01/12 | [Validação da entrega](VALIDACAO_ENTREGA_2026-12-01.md) |
| Comparar testes e migração em SQLite e PostgreSQL | [Paridade PostgreSQL](PARIDADE_POSTGRESQL_2026-12-02.md) |
| Triar incidências e comparar dois relatórios Trivy | [Fila e comparação Trivy](EVOLUCAO_FILA_TRIVY.md) |
| Vincular evidência de scanner a uma decisão humana de triagem | [Da evidência à decisão](FLUXO_EVIDENCIA_DECISAO.md) |
| Comparar PURLs declaradas por arquivo Trivy | [Identidade dos componentes](IDENTIDADE_COMPONENTES_SCANNER.md) |
| Configurar e interpretar os limiares da fila | [Política da fila](POLITICA_FILA.md) |
| Registrar hipóteses e análises ligadas a uma incidência | [Investigações](INVESTIGACOES.md) |
| Revisar alertas Wazuh e possíveis associações a ativos | [Importação e reconciliação Wazuh](IMPORTACAO_WAZUH.md) |
| Revisar e comparar versões de documentos CycloneDX | [Comparação de SBOMs](COMPARACAO_SBOM.md) |
| Abrir no Windows, preparar banco, atualizar e iniciar o agendador | [Instalação Windows](INSTALACAO_WINDOWS.md) |
| Instalar e atualizar em Fedora/RHEL | [Instalação Linux](INSTALACAO_LINUX.md) |
| Aprender o fluxo de telas e cada grupo de recursos | [Manual de uso](GUIA_DE_USO.md) |
| Entender funções e limitações em linguagem simples | [Guia simples](GUIA_SIMPLES_REANALISE_2026-11-10.md) |
| Entender a origem das informações de um ativo | [Procedência e evidências](RELATORIO_PROCEDENCIA_ATIVOS.md) |
| Interpretar a confiabilidade das fontes na fila e nos serviços | [Painel de confiabilidade das fontes](PAINEL_CONFIABILIDADE_FONTES.md) |
| Entender responsabilidades e contratos internos para a evolução do hub | [Arquitetura e contratos do hub](ARQUITETURA_HUB_MODULOS.md) |
| Acompanhar referências externas e prioridades do hub | [Plano de evolução a partir de outras aplicações](PLANO_ABSORCAO_HUB.md) |
| Interpretar o índice de qualidade das evidências | [Qualidade dos dados](QUALIDADE_DADOS.md) |
| Entender prioridades e mudanças entre registros | [Explicabilidade e mudanças — Fase 2](RELATORIO_FASE_2_2026-11-21.md) |
| Simular hipóteses financeiras contextuais e perdas | [Monte Carlo v2 — Fase 3](RELATORIO_FASE_3_2026-11-21.md) |
| Comparar prioridades com dados históricos locais | [Backtest de priorização — Fase 4](RELATORIO_BACKTEST.md) |
| Importar e revisar observações de scanners, GLPI e rede | [Observações offline — Fase 5](RELATORIO_FASE_5_2026-11-22.md) |
| Comparar scans, abrir chamados e emitir OpenVEX | [Remediação — Fase 6](RELATORIO_FASE_6_2026-11-22.md) |
| Preparar relatório de diretoria e consultar referências de evidência | [Visão executiva — Fase 7](RELATORIO_FASE_7_2026-11-24.md) |
| Relacionar serviços de negócio aos ativos | [Serviços de negócio](RELATORIO_SERVICOS_NEGOCIO.md) |
| Comparar uma intervenção e seu custo declarado | [Comparação de intervenções](RELATORIO_COMPARACAO_INTERVENCOES.md) |
| Examinar uma premissa de análise FAIR | [Sensibilidade FAIR](RELATORIO_SENSIBILIDADE_FAIR.md) |
| Importar resultados offline do OSV-Scanner | [Importação OSV](RELATORIO_IMPORTACAO_OSV.md) |
| Repetir e planejar a validação do percurso de decisão | [Validação do percurso](VALIDACAO_DECISAO_SEGURANCA.md) |
| Criar conta inicial, configurar SMTP/TOTP e recuperar acesso | [E-mail e MFA](EMAIL_E_MFA.md) |
| Criar e revogar credenciais de integração de leitura | [Credenciais de integração](CREDENCIAIS_INTEGRACAO.md) |
| Entender CVSS 3.1 e comparação com 4.0 | [Comparação CVSS](COMPARACAO_CVSS.md) |
| Criar e interpretar um cenário financeiro contextual | [Cenários financeiros em 30 dias](CENARIOS_FINANCEIROS.md) |
| Registrar e interpretar análise por fatores FAIR | [Guia FAIR em 30 dias](GUIA_FAIR_30_DIAS.md) |
| Preparar a empresa fictícia e explorar a teia de dependências | [Relatório e instruções de demonstração](RELATORIO_DEMO_TEIA_2026-11-17.md) |
| Conhecer a proposta visual Observatório | [Direção de arte, referências e validação](RELATORIO_INTERFACE_OBSERVATORIO_2026-11-17.md) |
| Testar o painel Sentinela e produtos com CVEs reais | [Relatório, fontes e condições](RELATORIO_SENTINELA_2026-11-17.md) |
| Cadastrar sensores de isca e importar eventos de demonstração | [Sensores de isca — fase 1](HONEYPOT_FASE1.md) |
| Executar com Docker, HTTPS e reunir evidências de 24 horas | [Docker para o trabalho](DOCKER_TRABALHO_2.md) |
| Repetir teste sintético de 100 logins no Docker | [Ensaio de carga no Compose](TESTE_CARGA_DOCKER.md) |
| Configurar servidor, atualização, backups e diagnóstico | [Implantação](IMPLANTACAO.md) |

Dentro da interface web, o menu **Guia rápido** oferece uma orientação resumida para
responsáveis pelo negócio, analistas e responsáveis pelo inventário. Acesso a dados
e ações depende das permissões de cada conta.

- [Sprint 5: requisitos, evidências e pendências](SPRINT5_RASTREABILIDADE.md).
- [Fase 0: resultados parciais e pendências](RELATORIO_FASE_0_2026-11-20.md).
- [Fase 0: credenciais e PostgreSQL](RELATORIO_FASE_0_2026-11-21.md).
- [Fase 1: qualidade, fontes e pendências](RELATORIO_FASE_1_2026-11-21.md).
- [Licença Apache 2.0 e componentes de terceiros](DECISAO_LICENCA.md).
- [Registro da aplicação da licença](RELATORIO_LICENCA_2026-11-21.md).

- [Melhorias da curadoria — relatório e testes](RELATORIO_MELHORIAS_CURADORIA_2026-11-15.md).
- [Análise dos CVEs da imagem Docker](RELATORIO_ANALISE_CVES_DOCKER_2026-11-15.md).
- [Avaliação da imagem Alpine e resultados dos testes](RELATORIO_IMAGEM_ALPINE_2026-11-15.md).
- [Demonstração integrada com login e TOTP](RELATORIO_DEMONSTRACAO_INTEGRADA_2026-11-15.md).
- [Atualização e recuperação com backup](RELATORIO_RECUPERACAO_UPGRADE_2026-11-15.md).
- [Afetação condicional no cenário financeiro](RELATORIO_AFETACAO_CONDICIONAL_2026-11-15.md).
- [Painel financeiro e perdas secundárias](RELATORIO_PAINEL_PERDAS_SECUNDARIAS_2026-11-16.md).
- [Cenários por fatores FAIR](RELATORIO_FAIR_APLICACAO_2026-11-16.md) e [motor matemático](RELATORIO_FAIR_MOTOR_2026-11-16.md).
- [Comparação de análises FAIR](RELATORIO_FAIR_COMPARACAO_2026-11-16.md).
- [Profundidade e vias de entrada FAIR](RELATORIO_FAIR_PROFUNDIDADE_2026-11-16.md).
- [Registro e exportação de simulações FAIR](RELATORIO_FAIR_REGISTRO_2026-11-16.md).
- [Exemplo e cópia de análises FAIR](RELATORIO_FAIR_USABILIDADE_2026-11-16.md).
- [Reação secundária comum e versão do modelo](RELATORIO_FAIR_SLEF_2026-11-16.md).
- [Triagem de scanner e retenção de iscas](RELATORIO_TRIAGEM_RETENCAO_2026-11-15.md).
- [Capacidade da imagem Alpine](RELATORIO_CARGA_ALPINE_2026-11-15.md).
- [Preparação para o servidor compartilhado](RELATORIO_PREPARACAO_SERVIDOR_2026-11-15.md).
- [Pesquisa em repositórios e melhoria aplicada](RELATORIO_PESQUISA_REPOSITORIOS_2026-11-15.md).
- [Curadoria de soluções e roadmap](curadoria/00-resumo-executivo.md).
- [Proposta: Monte Carlo com contexto empresarial](PROPOSTA_MONTE_CARLO_CONTEXTO.md).
- [Pesquisa: modelos financeiros, dados e grafos](PESQUISA_MODELOS_FINANCEIROS_E_GRAFOS_2026-11-15.md).

## Para compreender e avaliar

- [Explicação técnica do projeto](EXPLICACAO_SAURON.md): domínio, relações e cálculo.
- [Arquitetura atual](ARQUITETURA.md): camadas, serviços e pontos de integração.
- [Conteúdos aplicados](CONTEUDOS_APLICADOS.md): exemplos didáticos e reconstrução JSON.
- [Requisitos e rastreabilidade do Trabalho 2](RELATORIO_TRABALHO_2.md): itens
  presentes, parciais e pendentes, incluindo roteiro de apresentação.
- [Validação reproduzível](VALIDACAO.md): testes, carga e verificações disponíveis.
- [Índice automático de arquivos](INVENTARIO_ARQUIVOS_2026-11-10.md): localização
  dos arquivos versionados no início da reanálise; não é leitura manual integral.
- [Exemplos de SBOM, VEX e roteiros](exemplos/): material didático; não representa
  dados observados da sua organização.

## Histórico de evolução por recurso

Estes relatórios explicam o que mudou e por quê. Informações sobre o que ainda seria
implementado ou números de testes referem-se à data de cada fase; confira o manual
e o relatório mais recente para a situação atual.

1. [Fase 1 — EPSS e histórico](RELATORIO_FASE1_EPSS.md).
2. [Fase 2 — SSVC por incidência](RELATORIO_FASE2_SSVC.md).
3. [Fase 3 — componentes, SBOM e VEX](RELATORIO_FASE3_COMPONENTES.md).
4. [Fase 4 — relações por camada](RELATORIO_FASE4_RELACOES.md).
5. [Fase 5 — qualidade e cobertura](RELATORIO_FASE5_COBERTURA.md).
6. [Fase 6 — acesso e cenários de 30 dias](RELATORIO_FASE6_CONSOLIDACAO.md).
7. [Fase 7 — carga, cache e administrador inicial](RELATORIO_FASE7_CARGA_CACHE.md).

## Revisões, segurança e limitações

- [Organização da documentação, 10/11/2026](RELATORIO_DOCUMENTACAO_2026-11-10.md).
- [Reanálise de 10/11/2026](RELATORIO_REANALISE_2026-11-10.md).
- [Correção do CI em 10/11/2026](RELATORIO_CI_2026-11-10.md): histórico da correção
  inicial; confira também a execução mais recente do GitHub Actions para o estado atual.
- [MFA e servidor externo, 06/11/2026](RELATORIO_MFA_SERVIDOR_2026-11-06.md).
- [Auditoria crítica, 05/11/2026](AUDITORIA_CRITICA_2026-11-05.md).
- [Correção de e-mail, 05/11/2026](RELATORIO_CORRECAO_EMAIL_2026-11-05.md).
- [Revisão de segurança, 01/11/2026](RELATORIO_REVISAO_2026-11-01.md) e
  [etapa 2](RELATORIO_ETAPA2_2026-11-01.md).
- [Revisão crítica](REVISAO_CRITICA.md), [remediações](REMEDIACAO.md) e
  [análise comparativa](ANALISE_COMPARATIVA.md), mantidas como registros históricos.
- [Evidências registradas por fase](evidencias/): resultados daquela execução, não
  garantia de funcionamento do seu ambiente.

## Decisões de arquitetura

Os documentos abaixo são registros de decisões; alguns abordam possibilidades de
integração futura. A existência de uma proposta não significa que ela esteja ativa.

| Assunto | Registro |
|---|---|
| Componente afetado e matching | [001](adr/001-componente-afetado.md) · [003](adr/003-matching-deterministico.md) |
| Decisões humanas | [002](adr/002-decisoes-humanas.md) |
| Risco esparso e pesos | [004](adr/004-risco-esparso.md) · [008](adr/008-pesos-e-unidades.md) |
| Auditoria, retenção e backups | [005](adr/005-auditoria-e-retencao.md) · [007](adr/007-banco-backups.md) |
| MFA, recuperação e e-mail | [006](adr/006-mfa-e-recuperacao.md) · [013](adr/013-mfa-email.md) |
| Telemetria e sistema imune | [009](adr/009-telemetria.md) · [010](adr/010-imunologia-comportamental.md) |
| Automação reversível e EPSS/SSVC | [011](adr/011-soar-reversivel.md) · [012](adr/012-epss-ssvc-purple-team.md) |

Para contribuir, leia a [arquitetura](ARQUITETURA.md), rode os testes indicados em
[validação](VALIDACAO.md) e documente mudanças e limitações em um relatório próprio.
