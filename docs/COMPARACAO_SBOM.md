# Revisão e comparação de SBOMs

O Sauron já oferece importação offline do perfil CycloneDX JSON 1.5/1.6 e
OpenVEX em **Software → Importar e consultar SBOM/VEX**. O perfil aceita até
300 componentes planos com PURL e versão exatas, entre outros limites definidos
em [componentes e documentos](RELATORIO_FASE3_COMPONENTES.md); ele não é um
validador universal de CycloneDX. O documento importado é uma declaração, não
prova de instalação, de autoria ou de aplicabilidade das CVEs.

## Prévia e gravação

1. Selecione ativo, arquivo, escopo e origem e gere a prévia sem marcar a
   opção de gravação. A prévia exibe até 50 componentes, achados e declarações
   de cada categoria; o arquivo completo é validado. Ela não grava componentes,
   documentos ou incidências.
2. Reveja o resumo e os dados; selecione novamente o **mesmo arquivo**, conserve
   o mesmo ativo, escopo e origem e marque **Gravar após validar**.
3. A confirmação fica vinculada ao usuário, ao arquivo e aos campos por dez
   minutos. Mudança de conteúdo/contexto, token inválido ou expirado exige nova
   prévia. As permissões são verificadas novamente no serviço ao gravar.

O arquivo é salvo no banco como JSON normalizado, não como bytes originais. O
hash detecta divergência do conteúdo arquivado, mas não autentica o fornecedor.
Ao importar, achados com CVE já cadastrada podem criar incidências **SUGERIDA**;
incidências existentes não têm seu estado alterado automaticamente.

## Comparar versões arquivadas

Em **Documentos de componentes → Comparar duas SBOMs arquivadas**, informe o
número anterior e o atual. Os dois devem ser SBOMs do mesmo ativo e escopo;
origens diferentes são indicadas para revisão. O usuário escolhe a ordem e deve
conferir datas e proveniência: a importação posterior não comprova que o arquivo
represente uma versão operacional mais recente.

A comparação verifica o hash e reprocessa o conteúdo arquivado. Exibe PURLs
exatas novas, comuns ou ausentes e pares PURL/CVE declarados novos, comuns ou
ausentes. Uma mudança de versão gera uma PURL ausente e outra nova; não é
automaticamente classificada como atualização ou correção. Mudança de `bom-ref`
sem mudança de PURL não gera falso delta. O resultado é somente leitura, não
grava uma análise histórica e não altera o banco.

Ausência de um componente ou CVE no segundo documento não comprova remoção,
correção, cobertura nem ausência de risco. O operador deve validar fontes,
escopo, instalação e aplicabilidade antes de decisões. Não são feitas buscas
externas, inferências de conectividade, enriquecimento automático ou verificação
criptográfica da identidade do emissor.
