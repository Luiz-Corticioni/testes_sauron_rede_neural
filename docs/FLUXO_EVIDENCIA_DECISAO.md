# Da evidência de scanner à decisão de triagem

Este fluxo atende aos perfis offline Trivy, OSV e Grype delimitados. As
permissões de documentos e scanner se aplicam; a importação não executa scanner.
O registro é uma decisão humana de triagem, não uma confirmação de exploração
nem uma alteração automática do estado de tratamento da incidência.

1. Importe o relatório em **Scanner**: selecione ativo, escopo e origem, confira
   a prévia e reenvie o mesmo arquivo para confirmar. O sistema guarda o hash
   dos bytes e a identidade normalizada do resultado, não o arquivo original.
   A ficha de um ativo oferece um atalho à importação para contas autorizadas;
   ele sugere o ativo no formulário, onde a escolha pode ser revista. A prévia
   continua obrigatória e a troca do ativo após a prévia exige gerá-la novamente.
   Um identificador inexistente ou inválido não seleciona outro ativo.
2. Abra o relatório e o achado. Compare CVE, pacote, versão e contexto. A tela
   permite comparar PURLs declaradas por arquivo Trivy, OSV ou Grype com o
   cadastro quando compatíveis e inequívocas, dentro dos perfis restritos. CPE
   da SBOM é comparado apenas textualmente com o cadastro, não com o scanner.
   Consulte [os limites de identidade](IDENTIDADE_COMPONENTES_SCANNER.md). A
   origem e o hash não autenticam o arquivo; consulte os documentos do ativo.
   O relatório também aponta para a ficha do ativo e, quando a conta possui as
   permissões necessárias, para até 20 serviços cujo perímetro inclui esse
   ativo. A lista sinaliza truncamento; a associação não comprova que o serviço
   foi examinado ou afetado.
3. Registre uma revisão aplicável, não aplicável ou inconclusiva, com justificativa.
4. Na mesma tela, selecione uma incidência do mesmo ativo e CVE, o hash do arquivo
   revisado e a decisão: encaminhar para tratamento, investigar mais ou considerar
   não aplicável. Confira a explicação e confirme. Se houver exatamente um arquivo
   registrado, seu hash é pré-preenchido; com vários arquivos, use **Selecionar
   arquivo registrado**, confira a procedência e escolha o correto na lista
   paginada para voltar à revisão com o hash preenchido. Ainda é possível
   informá-lo manualmente. A seleção não grava uma decisão nem autentica a origem;
   a confirmação revalida o arquivo e as permissões. Relatórios legados sem hash permanecem sem essa
   procedência; não são preenchidos retroativamente.
5. Se não existir incidência, uma revisão aplicável com decisão de tratar pode
   criar uma incidência **sugerida**, desde que a CVE já esteja cadastrada e o
   ativo esteja operacional. Se existir uma incidência para o mesmo ativo e CVE,
   ela é reutilizada sem mudança de estado. Nenhum componente é associado
   automaticamente. Para CVE ausente, cadastre-a e volte à revisão.
   Se houver mais de um cadastro da mesma CVE, mesmo com diferenças de caixa,
   a criação de sugestão é recusada até que o catálogo seja regularizado.
6. Na lista de investigações da incidência, pessoas com permissão de leitura de
   documentos veem a decisão, autor, justificativas, revisão, relatório e hash.
   Um link abre o histórico do achado específico; outro retorna à fila com a
   incidência exata. Outros filtros anteriores, como serviço, não são preservados
   e precisam ser selecionados novamente.
   Uma revisão posterior ou divergência do ativo/CVE atual é sinalizada. Uma
   investigação e o tratamento da incidência continuam usando seus próprios
   fluxos e permissões. O histórico não afirma que uma mudança posterior de
   estado utilizou esta evidência: isso precisa ser declarado no tratamento.

Na revisão do achado, cada incidência candidata possui um link para sua seleção
exata na fila. O filtro não altera estado ou prioridade e combina-se aos demais
filtros. A fila não inclui incidências corrigidas; uma seleção vazia também pode
decorrer de outros filtros ou de um identificador inválido, sem demonstrar que
a incidência não existe. O link não confirma que o achado é aplicável.

Na fila, quem possui leitura de documentos vê também a última decisão de scanner
registrada para cada incidência exibida e um link ao relatório. Ela é histórica,
pode pertencer a uma revisão ultrapassada ou contexto que mudou, e não altera
a ordem da fila. A tela alerta sobre revisão posterior e divergência de ativo,
CVE ou arquivo; a verificação consulta até dez relatórios distintos por página.
Quando esse limite impede a consulta, a fila informa que o contexto não foi
verificado. Mesmo quando compatível, a comparação não comprova aplicabilidade,
nem avalia todas as mudanças possíveis. Confira a investigação antes de usar a evidência.
Contas sem permissão de documentos não
recebem o resumo nem o link.

A fila também mostra a última avaliação SSVC registrada para cada incidência,
incluindo o resultado histórico e a data de revisão. O prazo vencido é destacado;
um prazo ainda aberto não garante que o contexto permaneça igual. Abra o link
SSVC para conferir o contexto atual, evidências e necessidade de reavaliação.
O resumo é acessível a quem já pode consultar a incidência, o ativo e a
vulnerabilidade, sem mostrar a justificativa nem a remediação na fila. A
avaliação SSVC não altera automaticamente a ordem ou o estado da incidência.
A página SSVC indica os grupos do contexto que diferem do registro histórico,
sem apresentar novos valores no resumo. Inclusões e remoções também são
diferenças; registros antigos podem não conter todos os campos atuais. O resumo
agrupa categorias restritas quando faltam permissões para suas áreas. Ele não
identifica a causa da mudança nem comprova que o contexto não mudou entre
requisições. Os próprios dados históricos continuam disponíveis nessa página
às contas já autorizadas a consultar a avaliação.
A fila compara também os campos básicos registrados de incidência, ativo,
vulnerabilidade e data EPSS com os valores atuais, indicando divergência ou
dados antigos insuficientes. A ausência de divergência nesses campos não cobre
mudanças no conteúdo do componente, em relações, perímetros, VEX ou política;
o contexto completo precisa ser conferido na tela SSVC.
Com a incidência, ativo e vulnerabilidade já carregados, a comparação básica
não faz consultas adicionais ao banco; a página continua sujeita às demais
consultas e não há garantia de desempenho sob carga real.

Uma revisão só aceita uma decisão por incidência. Repetir o mesmo pedido é
idempotente; para registrar uma decisão diferente, crie outra revisão. A gravação
revalida permissões e revisão atual sob a trava de escrita, verifica ativo, CVE e
procedência, e audita a decisão na mesma transação. Falha de auditoria reverte a
decisão e eventual incidência sugerida. O histórico preserva decisões anteriores.

Justificativas e metadados ficam no banco e em backups; não inclua credenciais ou
dados pessoais desnecessários. O hash não é prova de autenticidade e os dados
podem estar incompletos. Essas regras não substituem revisão humana, aprovação de
correção nem validação com usuários e arquivos reais autorizados. A atualização
exige aplicar a migração `0058_decisaoachadoscanner` após backup verificado.
