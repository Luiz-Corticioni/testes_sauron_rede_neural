# Organizações no Alethion: fronteiras para uma evolução futura

Este documento registra uma proposta de arquitetura, não uma funcionalidade
multiempresa implementada. Hoje uma instalação compartilha banco, usuários,
permissões, arquivos e processos. As áreas do catálogo são navegação, não
organizações ou fronteiras de dados. Para operar instalações independentes,
veja [instâncias PostgreSQL separadas](INSTANCIAS_SEPARADAS_POSTGRES.md).

## Decisão para o estado atual

Uma instalação representa um único contexto operacional. Empresas diferentes
que precisem de separação devem usar instalações, bancos, volumes e configurações
distintos, administrados conforme suas necessidades. Isso não cria um painel
central, não permite comparação automática e não demonstra isolamento contra
quem administra o mesmo host. A execução e a recuperação efetivas dependem de
validação no ambiente de destino.

## Contrato necessário antes de compartilhar uma instalação

1. **Identidade e vínculo:** cada organização precisa de identificador próprio;
   contas e integrações devem ter vínculos explícitos e revogáveis com ela.
   O nome exibido não deve ser usado como identificador estável.
2. **Escopo selecionado:** cada operação deve receber contexto organizacional
   verificado. A escolha visual, a URL ou um campo enviado pelo navegador não
   podem, sozinhos, estabelecer qual conjunto de dados pode ser acessado.
3. **Dados relacionados:** ativos, incidências, serviços, perímetros,
   documentos, relatórios de scanner, decisões, cenários, eventos e suas
   referências devem pertencer a um escopo coerente. Relações entre escopos
   precisam ser recusadas ou tratadas por um contrato explícito aprovado.
4. **Operações derivadas:** consultas, grafos, simulações, filas, pesquisas,
   tarefas, caches, arquivos, exportações, auditoria e restauração devem
   preservar o escopo; chaves de cache e caminhos não podem confundir dados de
   organizações diferentes. O inventário atual precisa ser revisado ponta a ponta.
5. **Comparação:** resultados entre organizações devem ser produzidos a partir
   de conjuntos explicitamente autorizados, com origem, período, unidade e
   premissas identificados. A interface não deve interpretar dados ausentes como
   zero nem transformar estimativas em perdas reais.
6. **Histórico e migração:** registros existentes não possuem organização
   persistida. É necessário definir uma atribuição inicial verificável, tratar
   referências e identificadores, atualizar caches e backups, ensaiar migração
   e restauração em cópia descartável e documentar a reversão antes da mudança.

## Critérios mínimos de aceite para implementação futura

- Com duas organizações sintéticas, cobrir leituras e escritas de cada módulo,
  relações cruzadas, buscas, paginação, exportações e identificadores iguais.
- Exercitar tarefas em segundo plano, arquivos, caches e restauração com ambas
  as organizações, inclusive após troca ou revogação de vínculo.
- Verificar que resultados comparativos tragam origem, premissas e unidades e
  não apresentem dados não autorizados ou ausentes como valores observados.
- Medir custo e comportamento em PostgreSQL e na configuração de implantação
  escolhida; testar migração, falha e recuperação sem usar dados reais.
- Revisar a proposta e os resultados com responsáveis e usuários antes de
  anunciar a funcionalidade ou atender múltiplas empresas na mesma instalação.

A escolha entre bancos separados, esquemas separados ou tabelas com escopo
compartilhado ainda depende de requisitos de operação, custos e recuperação.
Nenhuma dessas opções fica comprovadamente isolada apenas por adicionar um
campo ou um filtro na interface.
