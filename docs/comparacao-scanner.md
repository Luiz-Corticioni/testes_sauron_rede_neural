# Comparação de relatórios Trivy importados

Em **Scanner offline**, importe cada relatório por prévia e confirmação e acesse **Comparar relatórios Trivy importados**. Selecione o anterior e o atual; os dois devem pertencer ao mesmo ativo, escopo e origem declarados, e o atual deve ter data posterior.

Para novos relatórios Trivy com exatamente um grupo de resultados, alvo explícito e lista `Vulnerabilities`, o Sauron guarda um resumo SHA-256 dos campos `Target`, `Class` e `Type`. Ele exige resumos iguais na comparação. Os nomes dos alvos não são armazenados. Relatórios anteriores à migração, relatórios sem alvo ou sem lista explícita, múltiplos grupos e OSV não são elegíveis. A migração não inventa proveniência para dados antigos. A comparação avulsa de arquivos continua disponível em Observações.

A comparação considera a combinação exata de CVE, pacote e versão. Uma atualização de versão aparece como uma ausência e uma adição. Identificadores não reconhecidos e registros inválidos são ignorados e quantificados; a ausência de um achado não prova correção. O alvo coincidente também não garante opções de execução, versões da base ou cobertura equivalentes: o operador deve verificá-las. A revisão dos achados é humana e não altera incidências automaticamente.

Para habilitar a funcionalidade em uma instalação existente, aplique as migrações Django durante a atualização e importe novos relatórios com os metadados descritos. Dados de produção devem ter backup verificado antes de qualquer migração.
