# Comparação de relatórios Trivy importados

Em **Scanner offline**, importe cada relatório por prévia e confirmação e acesse **Comparar relatórios Trivy importados**. Selecione o anterior e o atual; os dois devem pertencer ao mesmo ativo, escopo e origem declarados, e o atual deve ter data posterior.

Novas importações Trivy e OSV recusam JSON com chaves duplicadas ou números não
finitos, inclusive em campos não utilizados. Relatórios antigos não são alterados
retroativamente. Arquivos rejeitados precisam ser regenerados ou corrigidos na
origem antes de uma nova prévia.

Para novos relatórios Trivy com um ou mais grupos, alvo explícito e lista `Vulnerabilities` em cada grupo, o Sauron guarda um resumo SHA-256 dos campos `Target`, `Class` e `Type` e a associação de cada achado ao seu grupo. Ele exige os mesmos resumos nos dois relatórios, independentemente da ordem dos grupos, e rejeita alvos repetidos. Os nomes dos alvos não são armazenados. Relatórios antigos com um único alvo identificado continuam elegíveis; relatórios antigos sem identificação e OSV não são elegíveis. A migração não inventa proveniência para dados antigos. A comparação avulsa de arquivos continua disponível em Observações.

A comparação considera a combinação exata de alvo, CVE, pacote e versão. Uma atualização de versão aparece como uma ausência e uma adição; uma mudança de alvo também não é persistência no alvo original. A revisão existente é compartilhada por achados com a mesma CVE, pacote e versão de um relatório, mesmo em diferentes alvos; ela ainda não é individualizada por alvo. Identificadores não reconhecidos e registros inválidos são ignorados e quantificados; a ausência de um achado não prova correção. O alvo coincidente também não garante opções de execução, versões da base ou cobertura equivalentes: o operador deve verificá-las. A revisão dos achados é humana e não altera incidências automaticamente.

Na confirmação da importação, o sistema também registra o SHA-256 dos bytes do arquivo recebido, separado da assinatura normalizada usada para deduplicação. Arquivos com bytes diferentes podem produzir o mesmo relatório normalizado; cada hash distinto é associado ao mesmo relatório, sem reter o arquivo ou alterá-lo. A data é a primeira confirmação daquele hash, e cada tentativa confirmada continua na auditoria. Relatórios anteriores à atualização não recebem hashes inventados; uma reimportação registra apenas os bytes recebidos naquele momento. A ficha mostra no máximo 20 hashes recentes. O hash permite comparar bytes posteriormente, mas não prova autenticidade, origem ou cobertura do scanner e não recupera o arquivo.

Os hashes e autores ficam no banco junto ao relatório e fazem parte do backup lógico; não seguem a política de retenção das observações Wazuh. A listagem é limitada, mas o número de hashes distintos armazenados não tem limite próprio nesta fase. Planeje retenção e armazenamento antes de importar grandes volumes.

A ficha de achados mostra, quando existir, uma incidência candidata com o mesmo ativo e CVE. Essa busca não compara pacote, versão, alvo ou estado de correção e não cria nem atualiza vínculos; é apenas um acesso para revisão. A ausência de correspondência não prova que o ativo esteja seguro. O link para investigações respeita as permissões correspondentes.

Para habilitar a funcionalidade em uma instalação existente, aplique as migrações Django durante a atualização e importe novos relatórios com os metadados descritos. Dados de produção devem ter backup verificado antes de qualquer migração.
