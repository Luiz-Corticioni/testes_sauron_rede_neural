# Evolução do hub: referências, prioridades e evidências

Consolidação das pesquisas em `curadoria/`, `RELATORIO_PESQUISA_REPOSITORIOS_2026-11-15.md`,
`ROADMAP_ATUAL.md`, `ARQUITETURA_HUB_MODULOS.md` e nos ensaios Trivy e PostgreSQL.
Avaliações anteriores não comprovam o estado atual dos produtos ou sua adequação
ao ambiente do usuário. O Sauron/Alethion é um protótipo modular Django.

## Referências e lacunas

| Referência | Aprendizado a adaptar | Base atual e lacuna |
|---|---|---|
| [DefectDojo](https://docs.defectdojo.com/triage_findings/finding_deduplication/about_deduplication/) | Identidade de achados e histórico; evitar unir componentes ou alvos diferentes | Trivy/OSV, comparação e revisão têm limites explícitos de alvo e versão. |
| [Wazuh](https://documentation.wazuh.com/current/getting-started/architecture.html), [Greenbone](https://greenbone.github.io/docs/latest/background) | Conhecer origem, estado e limitações, sem recriar agentes ou scanners | Há painel de fontes e importação Wazuh offline; conexão e servidor não homologados. |
| [MISP](https://github.com/MISP/MISP), [IVRE](https://github.com/ivre/ivre), [IntelOwl](https://github.com/intelowlproject/IntelOwl) | Proveniência, contexto e execução rastreável | Há observações, relações e retenção; não se afirma integração ou equivalência funcional. |
| [Cowrie](https://docs.cowrie.org/en/latest/OUTPUT.html), [Sigma](https://sigmahq.io/sigma-specification/specification/sigma-rules-specification.html) | Tipos e identidades explícitos, proteção de dados e revisão | Revisão de iscas é limitada; replay e compatibilidade de regras exigem testes e licença próprios. |
| [FIRST EPSS](https://www.first.org/epss/using-epss) e [pesquisa matemática](PESQUISA_MODELOS_FINANCEIROS_E_GRAFOS_2026-11-15.md) | Explicar premissas, comparar cenários e separar sinais de risco de probabilidade local | Há Monte Carlo, sensibilidade e grafos; calibração independente e histórico real faltam. |
| [Comparação anterior](ANALISE_COMPARATIVA.md) e [curadoria](curadoria/05-matriz-comparativa.md) | Contexto por ativo, ações verificáveis e origem clara | Fichas e relatórios existem; avaliação humana permanece pendente. |

## Ordem de trabalho e critérios

1. **Confiabilidade e diagnóstico de importações.** Preservar dados, diferenciar
   sucesso de rejeição, controlar acesso e sanitizar falhas. Primeira entrega:
   eventos sanitizados de falha em formulários com arquivo, prévias processadas
   e gravação de scanner e observações; não abrange formulários sem arquivo,
   fornecedores, auditoria indisponível ou eventos antigos.
   Um sinal operacional sanitizado por fluxo sobrevive a rollback do banco e
   é limitado à última falha; não substitui auditoria nem armazenamento externo.
2. **Contratos e identidade de evidência.** Evoluir Trivy/OSV e observações
   com metadados e versões; testar duplicata, conflito, truncamento e retenção.
   O hash dos bytes recebidos de Trivy/OSV não substitui a assinatura
   normalizada. A tela de perfis de observações explica as identidades e os
   campos preservados; observações Trivy com achados exigem alvo declarado.
   Grype não preserva alvo: a separação por fonte depende do operador.
   Validação com exportações reais continua pendente.
3. **Triagem integrada e rastreabilidade.** Relacionar ativo, achado, revisão,
   serviço e investigação sem confirmar exploração ou correção automaticamente.
   A ficha de scanner liga cada achado visível à incidência candidata do mesmo
   ativo e CVE e compara textualmente nome e versão com o software já vinculado
   à incidência, quando presente. Essa comparação não confirma identidade,
   origem ou aplicabilidade. PURLs explícitas dos perfis Trivy, OSV e Grype
   podem ser comparadas por arquivo dentro dos limites documentados. O CPE é
   comparado textualmente entre a SBOM e o cadastro, sem comparação semântica
   ou com o scanner. A relação depende de revisão humana; veja
   [os perfis atuais](IDENTIDADE_COMPONENTES_SCANNER.md).
   O [fluxo de evidência até decisão](FLUXO_EVIDENCIA_DECISAO.md) registra uma
   decisão de triagem vinculada à revisão, arquivo e incidência, sem mudar seu
   estado automaticamente; revisão posterior exige reavaliação.
   Alertas Wazuh mostram decisões humanas por ativo e serviços nos perímetros
   atuais, sujeitos a permissões e sem afirmar impacto ou comprometimento.
4. **Operação de conectores.** Definir diagnóstico e reprocessamento manual
   apenas com contrato, armazenamento e idempotência adequados; homologar cada
   provedor e não repetir automaticamente envios de resultado incerto.
   Há links de falhas auditadas para iniciar nova prévia mediante reenvio pelo
   usuário. Isso não é reprocessamento de arquivo armazenado nem fila de jobs.
   Tentativas incertas de Jira/GLPI aceitam declaração auditada de consulta
   manual, sem alterar o estado ou autorizar um reenvio automático. A migração
   0057 é necessária; a integração com provedores reais permanece não homologada.
5. **Comunicação de risco.** Melhorar fontes, grafos, incerteza e relatórios com
   premissas reprodutíveis; não alegar calibração sem dados e revisão reais.
   O resumo executivo apresenta as origens declaradas de frequência e perdas e
   explica que P95 não é máximo. A comparação FAIR apresenta as premissas e
   origens das duas análises; a verificação das fontes segue humana.
6. **Homologação e maturidade.** Pessoas, servidor universitário, recuperação e
   carga dependem de ambiente autorizado. Multiempresa e serviços separados
   aguardam necessidade comprovada e testes de isolamento.
   O percurso automatizado com perfis fictícios cobre a importação, suas falhas,
   procedência e triagem; o protocolo de avaliação está atualizado para sessões
   futuras, sem substituir testes reais de uso ou de infraestrutura.

Cada alteração requer revisão crítica, testes adequados e commit. Etapas sem
acesso ou dados necessários permanecem pendentes. Testes com contas fictícias
não são avaliação humana. As referências orientam implementação própria; não
representam cópia de código nem transferência de licença.
