# PURL por arquivo de scanner

Na importação Trivy, o campo opcional `PkgIdentifier.PURL` pode fornecer uma
identidade declarada para o pacote ([exemplo de saída Trivy](https://github.com/aquasecurity/trivy/blob/main/docs/guide/configuration/reporting.md)).
Uma [PURL pode conter qualificadores e subcaminho](https://github.com/package-url/purl-spec);
esses elementos fazem parte da identidade e não são descartados para forçar
uma coincidência.

## Perfil implementado

Para cada arquivo Trivy confirmado, o perfil `sauron.trivy-purl/1` registra, por
achado normalizado, até oito PURLs distintas com versão exata correspondente à
versão declarada no achado. Aceita apenas PURLs sem subcaminho e qualificadores
`arch`, `distro` e `epoch`, com valores simples. Qualificadores ou subcaminhos
fora desse perfil são contabilizados como não suportados; não são armazenados
nem removidos para criar uma coincidência. Essa limitação não define quais PURLs
são válidas no padrão geral. Qualificadores repetidos também são recusados para
comparação, mesmo que o parser normalize um dos valores. A aplicação não acessa URLs nem verifica se o
componente está instalado.

Ocorrências com PURL ausente, não suportada ou acima do limite impedem uma
correspondência inequívoca quando houver PURL disponível. PURLs distintas para o
mesmo achado também são ambíguas. Se nenhuma PURL utilizável estiver disponível,
o resultado é indisponível, não ausência de componente. Arquivos Trivy ou OSV
com chaves JSON duplicadas ou números não finitos são recusados na prévia e na
importação. Registros antigos aceitos antes dessa validação não são alterados
retroativamente; seus metadados podem permanecer indisponíveis ou incompatíveis.
A revisão lista os motivos observados da ambiguidade, como PURLs diferentes ou
ocorrências sem identificador, sem deduzir uma correspondência a partir deles.

Os dados ficam ligados ao hash do arquivo recebido, não somente à assinatura
normalizada do relatório. Assim, arquivos com o mesmo resultado normalizado
podem ter PURLs diferentes. A assinatura, os achados e decisões já existentes
não são reescritos. Arquivos antigos sem metadados podem ser reimportados com
os mesmos bytes para análise; a operação é auditada.

O perfil Trivy também preserva GHSA válidos por arquivo, pacote, versão e hash do alvo
quando disponível, no complemento `sauron.trivy-ghsa/1` dos metadados. Alvo
ausente é mostrado como não informado; o hash não autentica a fonte. Avisos
não criam CVEs nem incidências e continuam fora do resumo de CVEs. Registros
antigos sem o complemento exigem reenvio dos mesmos bytes; a atualização é
auditada. Os outros detalhes do arquivo não são retidos.

O perfil `sauron.osv-purl/4` também preserva PURLs explicitamente declaradas em
`results[].packages[].package.purl`: aceita perfis restritos de PyPI, npm com ou
sem escopo, Maven Central (`Maven`, sem sufixo de repositório), Go com caminho
minúsculo, crates.io, NuGet e RubyGems. Exige nomes e namespaces coerentes e
versão exata igual à do pacote, além das mesmas
restrições de subcaminho e qualificadores. Outros ecossistemas, nomes ou versões
divergentes são marcados como não suportados; não se fabrica PURL a partir de
nome e ecossistema. Arquivos OSV antigos precisam ser reimportados com os mesmos
bytes para adquirir metadados, sem alterar a assinatura ou as decisões antigas.
Os perfis anteriores `/1`, `/2` e `/3` continuam consultáveis. Ao reimportar os mesmos
bytes, seus metadados são substituídos pelo perfil `/4` e a atualização é
auditada; não há cópia histórica separada do resultado anterior. A comparação
NuGet exige texto idêntico, ainda que o ecossistema trate nomes sem distinção de
caixa; essa restrição pode gerar resultados indisponíveis, nunca igualdade forçada.
O perfil `/4` também retém GHSA válidos declarados em `id` ou `aliases`, com
ecossistema, pacote e versão, separadamente por arquivo. São exibidos na prévia
e na procedência paginada; não criam incidências. CVEs em `aliases` continuam
seguindo a regra existente do OSV, como declarações do fornecedor que exigem
revisão. Arquivos antigos não têm avisos coletados até serem reenviados.

O perfil `sauron.grype-purl/2` aceita JSON Grype com lista `matches`,
`vulnerability.id` diretamente no formato CVE e `artifact.name/version/purl`.
A PURL é opcional e respeita os mesmos limites de versão, qualificadores e
subcaminho do Trivy. IDs GHSA válidos também são preservados como declarações
separadas por arquivo, com pacote e versão, sem conversão automática em CVE ou
incidência; continuam no total fora do resumo CVE. A visualização é paginada, e
os detalhes relacionados não são arquivados: reenvie a fonte para examiná-los.
Outros IDs indiretos e eventuais CVEs em objetos relacionados não são
convertidos em aliases. Metadados `/1` continuam disponíveis para comparação
de PURL e têm avisos desconhecidos; reenviar os mesmos bytes os atualiza para
`/2`, com registro de auditoria. A data é
declarada por quem importa; o perfil não preserva os alvos nem itens suprimidos
e não permite comparação histórica de relatórios Grype. A importação é offline,
não executa o scanner, e a igualdade de PURL não confirma aplicabilidade ou
instalação. A compatibilidade está limitada a esse formato, não às possíveis
versões e estruturas futuras de Grype. Referência: [exemplo de saída Grype](https://github.com/anchore/grype/issues/1378).
O ensaio `tests.test_scanner_grype.GrypeFixtureOficialTeste` usa a
[fixture pública do projeto Grype fixada neste commit](https://github.com/anchore/grype/blob/6b0f2cddd74bdd45a7381c2466465ecccfacb768/grype/presenter/json/testdata/snapshot/TestJsonImgsPresenter.golden),
com SHA-256 `d58dcfae420582f83169fd930021692f9dc1553b74dff99a82028334f0eb5b24`.
O arquivo versionado é usado por padrão; `SAURON_GRYPE_FIXTURE` pode apontar
para outra cópia idêntica. Trata-se de
fixture do fabricante, não de uma varredura real nem de homologação abrangente.

## Como usar

Ao consultar metadados já gravados, o sistema revalida o perfil e a forma
normalizada das PURLs. Identificadores malformados, duplicados ou fora do perfil
resultam em comparação indisponível, inclusive quando coincidem como texto com
o cadastro. A versão na PURL cadastrada também deve coincidir com a versão do
software vinculado; divergência torna a comparação indisponível. A reimportação
autorizada dos mesmos bytes recompõe metadados
divergentes da versão atual e registra a reconciliação na auditoria; perfis de
versão desconhecida não são substituídos. Revise a evidência novamente; o hash
não comprova a autenticidade da fonte.

Abra o relatório, escolha **Revisar** no achado e, em **Identidade declarada por
arquivo**, informe o hash do arquivo que será revisado. Quando existe um único
arquivo, seu hash é pré-selecionado. O sistema compara a PURL preservada com a
PURL do software já vinculado à incidência candidata, quando ambas existem e a
identidade do arquivo é inequívoca. Com várias incidências candidatas, selecione
explicitamente qual comparar. A tela identifica a incidência utilizada; se a
escolha ou arquivo for alterado no formulário de decisão, a confirmação é
recusada e a página pede nova conferência. A web também verifica mudanças nos
identificadores, componente e CVE antes de gravar, sob a trava de escrita. O
contexto assinado expira em 30 minutos e é vinculado ao usuário e à revisão;
isso não prova que a pessoa leu ou compreendeu a comparação. O serviço Python
continua acessível a outros chamadores autorizados sem esse contexto opcional.
Uma seleção inválida não produz comparação com outra incidência. A lista está
limitada a 20 candidatas.
Para uma incidência selecionada, a revisão também lista até 20 componentes
ligados a ela por achados de documentos da mesma CVE e do mesmo ativo. A PURL
de cada componente é comparada com as PURLs do arquivo escolhido, sujeita às
mesmas regras de ambiguidade. A lista é parcial quando o limite é excedido;
componentes sem esse vínculo não são descobertos por nome ou PURL. O resultado
exibido integra o contexto assinado da decisão: mudanças na lista apresentada
exigem nova conferência. Vínculos adicionais além do limite não são comparados
nem entram nesse contexto. Isso não altera a incidência nem comprova instalação.
A lista apresenta a quantidade de fontes documentais do mesmo ativo e os
metadados da importação mais recente de cada achado: tipo, origem, escopo,
data de importação e hash do JSON normalizado. A data não é necessariamente a
da observação e a origem é declarada, não autenticada. Na lista principal,
somente a fonte mais recente é detalhada. O contexto assinado inclui um resumo
dos metadados de até 200 vínculos de fontes dos componentes exibidos, em ordem
de identificador. Mudanças nesse recorte exigem nova conferência; acima do
limite, a tela avisa que o contexto é parcial. O resumo usa o hash registrado,
não lê nem autentica o conteúdo de todos os documentos. A divergência textual entre
PURLs é um indício para investigação, não prova de conflito material ou de
que produtos, versões ou aplicabilidade sejam diferentes.
O link **Consultar todas as fontes vinculadas** abre uma lista paginada de 25
documentos por página, limitada ao achado do mesmo ativo, incidência e CVE.
Ela mostra metadados e permite abrir cada documento autorizado, sem ler seu
conteúdo na listagem. Usuários sem acesso à revisão continuam sujeitos às
permissões de leitura. A navegação preserva o arquivo selecionado quando ele
pertence ao relatório. A assinatura continua limitada aos 200 vínculos do
recorte: alterações além desse limite podem passar despercebidas.
O teste geral de rotas inclui o identificador do componente; novos parâmetros
de rota precisam de uma amostra explícita nesse teste para evitar regressões
na construção dos URLs.
O teste do limite de fontes não presume que `bulk_create` preenche IDs em todos
os bancos e versões de SQLite: ele simula a ausência desse retorno e consulta
os IDs persistidos antes de criar os vínculos.
Uma igualdade é textual após normalização; ela não comprova instalação, origem,
autenticidade, alcance do scan ou aplicabilidade da CVE. Uma diferença não
comprova que são produtos distintos.
Na mesma página, a seção de SBOMs mostra até 20 referências de documentos já
vinculados ao software da incidência e ao mesmo ativo. Indica quando há uma
declaração da CVE vinculada naquele cadastro; ausência não prova que a CVE ou o
componente não existam. O CPE declarado no componente da SBOM é comparado
textualmente com o cadastro após uma verificação básica de formato. Se o dado
faltar, a estrutura não puder ser lida ou o conteúdo armazenado divergir do
hash registrado, o resultado é indisponível. O hash não autentica a origem. Texto
diferente não prova produtos diferentes; igualdade textual não valida o produto
ou sua instalação. Isso não implementa as regras de [CPE Name Matching do NIST](https://csrc.nist.gov/pubs/ir/7696/final),
nem compara automaticamente o CPE com o scanner ou o converte para PURL. No OSV, nome,
ecossistema e versão não são convertidos em PURL. Vínculos e documentos
são declarações, não comprovação de instalação. Mudanças na lista exibida ou no
CPE exigem nova conferência no fluxo web antes de registrar a decisão.
A leitura de conteúdo para a comparação CPE e a verificação da declaração de CVE
limita-se aos cinco documentos mais recentes entre os vínculos exibidos; os demais
são indicados como não verificados. A declaração é conferida pela referência exata
do componente no JSON CycloneDX validado e com hash íntegro. Duas referências podem
apontar ao mesmo software cadastrado sem que uma declaração de CVE para uma delas
se aplique automaticamente à outra. Conteúdo inválido, alterado ou referência
ausente resulta em declaração indisponível, não em ausência de CVE.
Decisões continuam humanas e registram o hash escolhido separadamente.

Diretriz de regressão: exercitar referências diferentes para a mesma PURL, com a
CVE declarada apenas para uma referência; também verificar conteúdo adulterado e
documentos fora do limite de leitura. Nenhum desses casos pode produzir uma
declaração positiva para referência não verificada. A assinatura do contexto de
decisão inclui o resultado e exige nova conferência quando ele muda.

As PURLs e seus metadados são dados declarados, potencialmente sensíveis, e
permanecem no banco e nos backups enquanto o registro de arquivo existir. Não
envie informações desnecessárias ou segredos. A remoção do registro de arquivo
remove seus metadados subordinados, mas decisões existentes protegem o arquivo
referenciado. Não há política automática de expiração desses registros.

A atualização exige backup e migração `0059_identificadoresarquivoscanner`.
Os testes locais não substituem validação com exportações autorizadas de
versões reais dos scanners e dos pacotes usados no ambiente.

Diretriz de interface: a página de detalhes do scanner deve apontar os perfis
de PURL Trivy, OSV e Grype e distinguir a comparação textual de CPE entre SBOM
e cadastro de uma comparação semântica ou com o scanner. A incidência é
agregada por ativo e CVE e pode reunir vários componentes; a comparação com o
software vinculado não dispensa a revisão dos demais.
