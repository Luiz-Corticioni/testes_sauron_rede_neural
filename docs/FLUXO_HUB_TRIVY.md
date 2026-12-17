# Fluxo operacional: Trivy, serviço e revisão

> **Atualização:** uma revisão, por si só, não muda uma incidência. Um fluxo
> posterior de decisão humana pode vinculá-la e, sob condições específicas, criar
> uma incidência sugerida. Consulte [Da evidência à decisão](FLUXO_EVIDENCIA_DECISAO.md).

Este fluxo usa relatórios Trivy JSON já gerados: o Sauron não executa o scanner.
A avaliação humana permanece necessária e a comparação não modifica incidências.

1. Cadastre o ativo. Para visualizar contexto de negócio, inclua-o no perímetro
   declarado de um serviço e informe responsável e impacto declarado.
2. Em Scanner, selecione o ativo, escopo e origem, envie o primeiro relatório e
   confira a prévia, a data e a quantidade de achados ignorados. Confirme com o
   mesmo arquivo e contexto; a prévia expira e precisa ser refeita se mudarem.
3. Repita com o segundo relatório, posterior ao primeiro, do mesmo ativo,
   escopo, origem e conjunto de alvos. Consulte as limitações de cobertura e de
   formato na própria tela. O perfil aceito é restrito e exige `CreatedAt` com
   fuso. Não há garantia de compatibilidade com toda saída de Trivy.
   Os perfis Trivy e OSV do scanner reconhecem CVEs com dígitos ASCII e até 30
   caracteres; identificadores fora desse contrato são contados como ignorados.
   Os perfis de observações CSV recusam listas de CVEs inválidas. Isso não
   verifica se a CVE existe ou se o componente está realmente afetado. Dados
   importados antes da alteração não são reprocessados automaticamente.
   JSON com campos duplicados, constantes não finitas ou valores fora da
   representação finita do processo é recusado antes da importação.
4. Em Comparar relatórios, confira contexto, datas, contagem de ignorados e
   achados adicionados, persistentes e ausentes. A identidade dos alvos não
   garante que configurações, bases de dados e cobertura tenham sido iguais.
   Uma mudança de versão aparece como uma ausência e uma adição.
5. Usuários com acesso à leitura de serviços podem consultar os serviços cujos
   perímetros incluem o ativo. Essa associação é declarada e não comprova
   dependência, impacto ou exploração. São exibidos até 50 serviços.
   Na ficha do serviço, o link para a fila seleciona incidências não encerradas
   de ativos do perímetro atual. A seleção exige as permissões de leitura do
   serviço e da fila, não muda a ordenação nem prova impacto no serviço. A fila
   também aceita o identificador do serviço no formulário; filtros inválidos ou
   sem autorização não exibem o inventário completo por engano e apresentam
   aviso genérico, sem confirmar se o serviço existe.
   Um teste sintético compara a quantidade de consultas para uma e 21
   incidências na página, sem avaliações SSVC ou decisões de scanner. Ele não
   mede latência, concorrência ou carga real.
6. Com as permissões de escrita para documentos, abra a revisão do achado pela
   comparação. Se houver uma incidência com o mesmo ativo e CVE, ela aparece
   como possível contexto: confirme componente, versão e aplicabilidade. São
   exibidas até 20 incidências. Sem coincidência, não se conclui ausência de risco.
7. Registre a revisão com justificativa e, quando necessário, trate a incidência
   pelo fluxo de decisões existente. A revisão de scanner não cria, associa nem
   altera uma incidência. A ausência de um achado não comprova correção.

Na lista de achados, **Histórico** mostra até 50 relatórios recentes do mesmo
ativo, escopo, origem e formato, além da referência quando necessário. A
identidade é a CVE, pacote e versão exatos: versões diferentes não são unificadas.
Para relatórios Trivy com grupos e conjunto de alvos compatíveis, a tela mostra
em quais alvos de referência o achado foi encontrado ou não. Sem associação
suficiente, informa que a comparação do alvo é indisponível. A identidade de
alvos não comprova configuração ou cobertura equivalentes, e itens ignorados são
informados em cada relatório. Ausência não comprova correção. Relatórios são
ordenados pela data observada e mostram separadamente a data de importação.

Usuários com permissões de escrita de documentos veem também as revisões do
achado, limitadas às 500 revisões mais recentes dos relatórios consultados; se
o limite for atingido, a tela avisa. Revisões são associadas ao relatório e à
CVE, pacote e versão, não a um alvo específico. O histórico não relaciona
automaticamente incidências nem reúne decisões, chamados ou versões diferentes.

Na ficha de um serviço, usuários com permissões de leitura de documentos podem
ver os 20 relatórios mais recentes dos ativos do perímetro, ordenados pela data
observada. O aviso indica quando há mais registros. Cada entrada informa origem,
escopo, datas e achados ignorados. Esse recorte não garante que todos os ativos
tenham sido verificados, nem estabelece dependência ou impacto no serviço.

O teste automatizado cobre prévia, importação, comparação, acesso ao serviço,
revisão e preservação das incidências. Outro teste usa dois relatórios reais
de um alvo de laboratório e contas fictícias com perfis distintos; consulte o
[registro do ensaio](ENSAIO_TRIVY_REAL_2026-12-06.md). A validação com pessoas
da operação e com dados de um ambiente organizacional continua pendente.
