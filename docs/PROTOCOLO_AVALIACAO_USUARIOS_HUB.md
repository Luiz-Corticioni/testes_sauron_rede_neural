# Protocolo de avaliação do Sauron como hub

Este é um planejamento; nenhuma avaliação com pessoas ocorreu como parte deste
documento. Sua finalidade é descobrir dificuldades de uso e interpretação, não
certificar a segurança da aplicação ou a qualidade das decisões.

## Preparação

- Use uma instância isolada com dados de laboratório e contas individuais, sem
  informações privadas de organizações nem senhas compartilhadas.
- Prepare um serviço, seu perímetro, um ativo e os dois relatórios Trivy
  autorizados documentados no [ensaio local](ENSAIO_TRIVY_REAL_2026-12-06.md).
- Se usar o perfil Wazuh, habilite a importação de observações e prepare apenas
  alertas sintéticos. Consulte [o formato aceito](IMPORTACAO_WAZUH.md).
- Confira permissões previamente: nas configurações padrão, gerentes podem
  importar e revisar observações; operadores e auditores não recebem leitura
  dessas observações. A revisão de scanner também exige permissões de escrita
  de documentos. Não altere permissões em produção para viabilizar o exercício.
- Combine duração, finalidade, anotação de resultados e eventual gravação com os
  participantes. Não registre senhas, códigos MFA, tokens ou dados pessoais
  desnecessários. Use identificadores como P1, P2 e P3.

## Participantes e tarefas

Idealmente, convide ao menos uma pessoa com conhecimento de segurança, outra de
operação e outra com perspectiva de gestão. Uma mesma pessoa pode desempenhar
mais de um papel; registre quem participou e não trate uma simulação de contas
como participação humana. O facilitador deve fornecer os objetivos sem ditar a
sequência de cliques; ajudas devem ser anotadas.

| Tarefa | Perfil com permissões adequadas | Evidência de conclusão |
|---|---|---|
| Encontrar um serviço e os ativos do perímetro | Leitor de serviços | Identifica responsável e explica que pertencimento não comprova impacto |
| Importar dois relatórios Trivy | Gerente ou usuário autorizado | Confere prévia, contexto, datas e confirma os mesmos arquivos |
| Comparar resultados | Leitor de documentos | Identifica adicionados, persistentes e ausentes e explica limites da comparação |
| Revisar um achado | Usuário com permissões de escrita de documentos | Registra justificativa sem afirmar que a incidência mudou automaticamente |
| Consultar uma incidência sugerida | Usuário com leitura de incidências | Verifica ativo, CVE, componente e versão antes de propor decisão |
| Interpretar cenário financeiro | Usuário com leitura financeira | Explica horizonte de 30 dias, premissas e que P95 não é perda máxima |
| Guardar e baixar análise de sensibilidade | Usuário com permissão de cadastro financeiro | Localiza o histórico e identifica a origem declarada das faixas |
| Revisar alerta Wazuh sintético, se habilitado | Gerente com permissão de observações | Explica que um alerta de regra não confirma comprometimento |

Use os relatórios e cenários como insumos de laboratório. Um resultado ausente
em um relatório não comprova correção; o facilitador deve registrar se essa
distinção foi compreendida sem fornecê-la antecipadamente como resposta.

## Ficha de observação

Para cada tarefa, registre participante, papel, data, versão/commit e ambiente,
resultado (concluída sem ajuda, concluída com ajuda, não concluída ou não
executada), tempo aproximado, dúvidas, ajuda fornecida e sugestão do participante.
Documente também se dados incompletos ou uma limitação do ambiente impediram o
exercício. Não interprete a falta de execução como fracasso do participante.

Após cada sessão, peça à pessoa que descreva com suas palavras o que a tela
mostrou, o que faria a seguir e o quanto confiaria na informação. Registre
evidências e divergências; classifique problemas por impacto e frequência
observados, sem supor que uma amostra pequena representa todo o mercado.

## Encerramento

Agrupe as melhorias em segurança, clareza, fluxo e dados. Priorize primeiro
interpretações que possam levar a decisões erradas, permissões inadequadas e
perda de dados; depois, dificuldades de navegação e apresentação. Corrija e
repita as tarefas relevantes com participantes, preservando resultados
anteriores. Uma execução bem-sucedida não substitui teste de carga, recuperação,
auditoria independente ou homologação do servidor.
