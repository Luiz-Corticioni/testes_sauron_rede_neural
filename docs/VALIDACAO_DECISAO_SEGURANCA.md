# Validação do percurso de decisão de segurança

## Evidência automatizada

O teste `tests.test_percurso_decisao` executa um percurso sintético com banco descartável: declara um perímetro e serviço, importa um resultado OSV fictício por prévia e confirmação, registra revisão inconclusiva, confere que não surgiu incidência automática, consulta a procedência e compara análises FAIR com custo declarado e sensibilidade. Utiliza o cliente de testes do Django e uma sessão com MFA preparada pela fixture; não executa varredura nem acessa um servidor SMTP ou fonte externa. A suíte completa passou com 537 testes Django, incluindo esse percurso, e Ruff passou.

Esse teste demonstra somente o comportamento coberto pelo cenário e não comprova utilidade para usuários reais, segurança integral, desempenho em produção nem implantação de rede. Análises FAIR continuam ligadas a ativos, não automaticamente ao serviço. O custo declarado na comparação é temporário; a análise de sensibilidade não calcula valor formal da informação.

## Roteiro para validação com pessoas

Com autorização da organização e em ambiente de demonstração separado, fornecer dados fictícios para pelo menos duas perspectivas: analista de segurança e responsável por um serviço de negócio. As pessoas devem executar as tarefas sem receber a resposta previamente:

1. Identificar o serviço de faturamento e seus ativos declarados.
2. Distinguir um achado sem revisão de uma incidência confirmada, localizando a origem e a data declarada.
3. Apontar que informações ainda precisam ser verificadas antes de decidir.
4. Comparar dois cenários de 30 dias e explicar o efeito do custo declarado.
5. Examinar a sensibilidade de uma premissa e explicar os limites do resultado.

Registrar, com a permissão dos participantes, o resultado de cada tarefa, dúvidas, erros de interpretação e o tempo observado. Usar critérios previamente definidos: conclusão sem ajuda, identificação correta de dados desconhecidos e ausência de interpretação da simulação como perda garantida. Tempo e satisfação só devem ser comparados depois de definir amostra, contexto, referência e método. Evitar coletar dados pessoais ou financeiros reais no primeiro ensaio.

## Estado

O percurso automatizado é uma validação sintética. Não houve entrevista, ensaio presencial, teste com cliente, estudo estatístico ou mensuração de ganho operacional nesta etapa. Não preencha resultados de participantes nem afirme benefícios antes de realizá-los.

## Relatórios técnico e executivo

Na **Fila de decisões**, usuários autorizados podem baixar o relatório técnico
em HTML imprimível. Ele contém até 200 incidências não corrigidas na ordem da
fila completa, sem aplicar os filtros da tela. O documento mostra total,
limite, regras e contexto dos dados; o download e o hash do conteúdo são
auditados. Na **Visão executiva**, a exportação independente apresenta os
indicadores agregados e a execução financeira selecionada. Ambos contêm dados
potencialmente sensíveis. O navegador pode imprimir o HTML em PDF; a exportação
não controla cópias posteriores.

Antes de qualquer afirmação de validação com usuários, registre para cada
ensaio: perfil (analista ou gestor), versão/commit, data, cenário fictício,
tarefa, conclusão sem ajuda/com ajuda/não concluída, interpretação das
limitações, dificuldades e alterações sugeridas. Proponha ao analista que
explique a origem, idade e prioridade de um achado técnico; ao gestor, que
identifique escopo, premissas, incerteza e uma decisão possível no executivo.
Não use nomes ou dados reais sem necessidade. Faça uma nova rodada após as
correções e mantenha separados os resultados observados e as hipóteses.
