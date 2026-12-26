# Contratos de importação do hub

Revisão de 24/12/2026. Esta tabela descreve os perfis implementados, não
compatibilidade geral com todas as versões dos produtos. As importações são
offline; não executam scanners nem estabelecem conexão com fornecedores. O
resultado e sua associação ao inventário continuam sujeitos à revisão humana.

| Entrada | Perfil aceito e data | Identidade e limites relevantes |
|---|---|---|
| Scanner Trivy | JSON com `SchemaVersion` 2; `CreatedAt` com fuso. | Até 2 MiB, 500 grupos e 5.000 itens. Normaliza CVE direta, pacote e versão. GHSA válidos são preservados por arquivo com hash do alvo quando disponível, sem conversão em CVE ou incidência. Comparação requer identidade de alvo e cobertura compatíveis. PURL explícita de CVE é comparada por arquivo. |
| Scanner OSV-Scanner | JSON com lista `results`; data da varredura informada por quem importa com fuso. | Até 2 MiB, 500 grupos e 5.000 itens. CVEs diretas ou em aliases são deduplicadas por CVE, ecossistema/nome e versão; GHSA em `id` ou `aliases` são preservados por arquivo, sem criar incidências. PURLs explícitas são verificadas em ecossistemas delimitados; não se inventa uma PURL a partir do nome. Não há comparação geral de relatórios OSV. |
| Scanner Grype | JSON com lista `matches`; data declarada com fuso. | Até 2 MiB e 5.000 itens. CVEs diretas entram no resumo; GHSA válidos são preservados por arquivo como avisos, com pacote e versão, sem inferir CVE ou criar incidências. PURL explícita de CVE é analisada por arquivo. Não há comparação geral de relatórios Grype. |
| SBOM | CycloneDX JSON 1.5/1.6 no perfil de componentes planos. | Até 2 MiB, 300 componentes e 500 pares componente/identificador. CVEs diretas são reconciliadas; GHSA e PYSEC são exibidos como declarações do documento, sem inferir CVEs ou gerar incidências. Serviços e componentes aninhados não são aceitos. Vínculos declarados não comprovam instalação. |
| VEX | OpenVEX JSON com contexto v0.2.0, sem resolução JSON-LD externa. | Declarações e referências seguem o perfil validado; não encerram incidências automaticamente. Veja [componentes e identidade](IDENTIDADE_COMPONENTES_SCANNER.md). |
| Observações | Perfis `trivy`, `grype`, `openvas`, `nessus`, `glpi_csv`, `glpi_json`, `firewall` e `wazuh`. | Entrada separada da importação de scanner: até 2 MiB e 5.000 observações, com extração e retenção delimitadas por perfil. Uma observação não se torna incidência automaticamente. Veja [Wazuh](IMPORTACAO_WAZUH.md). |

Os perfis usam validação própria, recusam estruturas inválidas e identificam
itens ignorados quando aplicável. Ausência em um resultado não comprova correção
ou cobertura completa. A comparação CPE atualmente é textual entre SBOM e
cadastro; não implementa correspondência semântica CPE nem comparação com o
scanner. A igualdade de PURL ou hash não autentica a origem nem prova instalação.
As regras completas e limites de extração estão nos testes e em
[identidade de componentes](IDENTIDADE_COMPONENTES_SCANNER.md).

## Fixtures públicas fixadas

Em 24/12/2026 foram utilizados arquivos públicos, agora incluídos em
`tests/fixtures` com atribuição de origem e licença. Todos são verificados por
SHA-256 antes da leitura. Não são
varreduras de uma organização e não demonstram compatibilidade universal.

| Origem | Arquivo fixado | SHA-256 | Verificação |
|---|---|---|---|
| Projeto Trivy, commit `e1fd17a0ea4a8cf24bc4b4dd7e2cfbf4bb31b994` (tag v0.74.0) | [`debian-buster-ignore-unfixed.json.golden`](https://github.com/aquasecurity/trivy/blob/e1fd17a0ea4a8cf24bc4b4dd7e2cfbf4bb31b994/integration/testdata/debian-buster-ignore-unfixed.json.golden) | `df62b2a1173b75dfa593da157e0cd5e2fffa5cf476cf7d422a416120b66019c5` | Exemplo oficial de teste, com versão interna `dev` e um achado; prévia, confirmação e reimportação exercitadas sem alterar incidências. O alvo é fictício e não demonstra cobertura de uma instalação. |
| Projeto DefectDojo, commit `83ed119721d801dd4461e9e1f7473761ffadc0ae` | [`report_detail_v2.csv`](https://github.com/DefectDojo/django-DefectDojo/blob/83ed119721d801dd4461e9e1f7473761ffadc0ae/unittests/scans/openvas/report_detail_v2.csv) | `4ff858e7a9d2bfe3d60cb8a95cec357936711ae2e87ccc82a0ecd349edf0d29a` | Fixture pública de teste OpenVAS com uma linha e 93 CVEs. Exercita prévia, importação e repetição de observações, sem alterar incidências; não comprova origem operacional, versão do scanner ou cobertura de uma instalação. Licença BSD incluída. |
| Projeto DefectDojo, mesmo commit | [`nessus-template.csv`](https://github.com/DefectDojo/django-DefectDojo/blob/83ed119721d801dd4461e9e1f7473761ffadc0ae/unittests/scans/tenable/nessus/nessus-template.csv) | `75515bd2972044d82ddcafa38bce56d8ad8c392a2721527057d9ba97546276ab` | Fixture pública de teste Nessus com cinco achados e dois alvos de exemplo. Prévia, importação e repetição preservam apenas os campos do perfil, sem alterar incidências. Não comprova versão, origem operacional ou compatibilidade geral. Mesma licença BSD incluída. |
| Projeto OSV-Scanner, commit `39c075afd740cfff8a573a85e51547500e22147d` | [`test-vuln-results-a.json`](https://github.com/google/osv-scanner/blob/39c075afd740cfff8a573a85e51547500e22147d/internal/output/testdata/test-vuln-results-a.json) | `9c10ec5f7e7b73ee23015c43764a805c73bb232893626f22977bc95bc888b0e9` | Dois achados distintos; aliases repetidos de uma CVE não criam terceiro achado. A fixture não declara PURLs: identidade fica indisponível. Prévia, confirmação e reimportação foram testadas. |
| Projeto Grype, commit `6b0f2cddd74bdd45a7381c2466465ecccfacb768` | [`TestJsonImgsPresenter.golden`](https://github.com/anchore/grype/blob/6b0f2cddd74bdd45a7381c2466465ecccfacb768/grype/presenter/json/testdata/snapshot/TestJsonImgsPresenter.golden) | `d58dcfae420582f83169fd930021692f9dc1553b74dff99a82028334f0eb5b24` | Teste existente exercitou importação e identidade, sem inferir cobertura. |
| Projeto CycloneDX sbom-utility, commit `28ab4d577b7f7c26474714e034afbe540009d11c` | [`cdx-1-5-mature-example-1.json`](https://github.com/CycloneDX/sbom-utility/blob/28ab4d577b7f7c26474714e034afbe540009d11c/test/cyclonedx/1.5/cdx-1-5-mature-example-1.json) | `236f2aaa25674d34a7a5d9ca765a185cb4bc7fa18951a3e9967d919172c8c1db` | Exemplo público 1.5 com dois componentes; prévia web, confirmação e reimportação exercitadas. Não é exportação autorizada de uma instalação real. |
| Projeto CycloneDX sbom-utility, mesmo commit | [`cdx-1-6-test-bom-best-practices.json`](https://github.com/CycloneDX/sbom-utility/blob/28ab4d577b7f7c26474714e034afbe540009d11c/test/custom/cdx-1-6-test-bom-best-practices.json) | `d7a5efd1058af84c619d5f4f24aa0a7db5272ceb742965bed14f59deebcfc73c` | Exemplo 1.6 recusado: a origem da dependência não corresponde ao `bom-ref` da raiz nem aos componentes. Não há gravação parcial; a rejeição não implica incompatibilidade com todo o 1.6. |
| Projeto requirements-check, commit `10746140538e0a825ad9c6997c855b913b4af29f` | [`sample-sbom.json`](https://github.com/manfred-kaiser/requirements-check/blob/10746140538e0a825ad9c6997c855b913b4af29f/examples/sample-sbom.json) | `be4f0cf41491eb554747a7f0a080c876cf2bb36c7f2db0b65fa0dce4edb2548d` | SBOM 1.6 de exemplo com 18 componentes, 58 avisos GHSA e três PYSEC. A prévia, importação e reimportação preservam os identificadores sem gerar incidências; referências a CVEs não são assumidas automaticamente como aliases. |
| Projeto Syft, commit `34cc8f92b7eaca8d4c4fee1bb5245ea4445c549f` | [`1.6.json`](https://github.com/anchore/syft/blob/34cc8f92b7eaca8d4c4fee1bb5245ea4445c549f/syft/format/cyclonedxjson/testdata/identify/1.6.json) | `d0f20b3712dcea72cc040a6508263416ab34a88ede833f25b5bcc0c7e5fad87a` | Exemplo público 1.6 com um componente Go, sem achados; prévia, confirmação e reimportação exercitadas, sem alterar incidências. Não demonstra compatibilidade universal. |
| Projeto OpenVEX go-vex, commit `0bd1a91e57cd13a7bb84900692320c28f10905fd` | [`v0.2.0.json`](https://github.com/openvex/go-vex/blob/0bd1a91e57cd13a7bb84900692320c28f10905fd/pkg/vex/testdata/v0.2.0.json) | `b4bd86d5855f94bcac0a92d3100ae7b85d050bd2e5fb9037a200e5f5f0b073a2` | Exemplo público contém subcomponentes: o perfil atual o recusa explicitamente, sem gravar declarações ou alterar incidências. Não demonstra suporte geral a OpenVEX. |
| Projeto OpenVEX vexctl, commit `fb21c788cc321be3d5c00cd262e18ca336ffbd94` | [`demo.vex.json`](https://github.com/openvex/vexctl/blob/fb21c788cc321be3d5c00cd262e18ca336ffbd94/examples/openvex/demo.vex.json) | `73bfcc55f59010862753cecea559f81ff25633eb572061b7b054617f2282cae7` | Um status declarado `fixed` para dois produtos com arquiteturas diferentes. Prévia e reimportação preservam as duas declarações, sem corrigir incidências automaticamente. |

Para repetir, execute `python manage.py test tests.test_scanner tests.test_contrato_scanner
tests.test_scanner_osv tests.test_scanner_grype tests.test_documentos_componentes`
no ambiente de teste. Os arquivos
versionados são usados por padrão; `SAURON_OSV_FIXTURE` e `SAURON_GRYPE_FIXTURE`
podem indicar outras cópias dos mesmos arquivos, sujeitas à mesma verificação de
hash. Ausência ou alteração dos arquivos causa falha explícita no teste.

## Evidência e pendências

Os conjuntos de scanner, identidade e contratos foram executados em SQLite e
PostgreSQL descartáveis com as duas fixtures: 66 testes em cada banco, com três
ignorados somente em SQLite. O teste adicional de prévia/reimportação da fixture
OSV e o de normalização passaram nos dois bancos. Também foram executados 46
testes de documentos, comparação SBOM e contratos de observações em cada banco,
todos aprovados.

Depois de incorporar as fixtures, os mesmos oito módulos foram executados
em conjunto sem variáveis de fixture: 113 testes passaram em SQLite (três
ignorados por exigirem PostgreSQL) e 113 passaram em PostgreSQL descartável.

Após reforçar a validação e a reimportação de metadados por arquivo, esses
módulos e a suíte de decisões executaram 139 testes: passaram em SQLite com
quatro exclusivos de PostgreSQL ignorados e passaram integralmente em
PostgreSQL descartável. A revisão humana continua necessária.

O fluxo `tests.test_trivy_relatorios_reais` também foi repetido nos dois bancos
com o par de relatórios Trivy 0.76.2 do laboratório já documentado. Os hashes
conferiram e os testes passaram com contas sintéticas de perfis distintos. Os
arquivos permanecem fora do repositório; não representam dados da universidade
ou avaliação com pessoas. Veja [o ensaio original](ENSAIO_TRIVY_REAL_2026-12-06.md).

A suíte de documentos e comparação de SBOM executou 40 testes em cada banco
após a inclusão do exemplo CycloneDX. Após acrescentar o exemplo OpenVEX,
três testes específicos de fixtures e de versões desconhecidas passaram em
cada banco. Um exemplo OpenVEX exercita rejeição por subcomponentes; outro,
do vexctl, exercita importação e reimportação de duas declarações.
Após conferir a versão cadastrada contra a PURL do software, 90 testes de
identidade, scanners e decisões passaram em cada banco; quatro testes exclusivos
de PostgreSQL foram ignorados em SQLite.

Em 25/12/2026, os módulos `tests.test_scanner` e `tests.test_contrato_scanner`
executaram 15 testes em SQLite e 15 em PostgreSQL descartáveis, incluindo a
fixture oficial Trivy e casos de rejeição. Esta fixture não substitui os dois
relatórios de laboratório mantidos fora do repositório nem comprova outros
formatos ou ambientes.

Um exemplo público CycloneDX 1.6 fixa o comportamento de rejeição para uma
dependência com origem ausente. A fixture Syft exercita o caso de sucesso 1.6;
sua ausência de achados não demonstra cobertura de documentos com vulnerabilidades.
Os 33 testes do módulo de documentos passaram em SQLite e PostgreSQL
descartáveis após a inclusão desse caso.
O teste anterior de rejeição da SBOM com GHSA foi substituído pela validação do
novo fluxo de declarações. Os avisos são derivados do JSON normalizado arquivado,
com verificação de integridade no detalhe. O JSON contém referências originais,
disponíveis no download e no backup; o hash não autentica o fornecedor. Ainda não
há reconciliação automática com CVEs, EPSS ou KEV. O
índice SBOM permite filtrar avisos por componente ou identificador, vinculando
cada entrada ao item e documento original. CVEs em `references` são exibidas
como referências declaradas, não como equivalência comprovada. A indexação de
documentos novos ocorre na importação; para documentos antigos, a pessoa
autorizada pode selecionar “Indexar avisos deste documento” na tela do documento,
ou reimportar os mesmos bytes. A integridade é verificada; divergência entre o
índice existente e o documento interrompe a operação. A migração `0064_avisosbom`
cria o índice vazio e não altera registros antigos automaticamente. A migração
`0065_revisaoaliassbom` acrescenta o histórico de revisão humana de referências
GHSA–CVE de SBOM. A migração `0066_aliasscanner_revisaoaliasscanner` acrescenta
índice e revisões para pares preservados de scanners; a migração
`0067_aliasscanner_alvo_sha256` acrescenta o alvo declarado pelo Trivy.

O perfil `sauron.osv-purl/5` também preserva pares GHSA–CVE declarados no mesmo
registro de vulnerabilidade OSV, por arquivo e pacote, com limite de 5.000 pares.
Identificadores em registros distintos não são associados. Perfis anteriores não
contêm esses pares; para coletá-los é necessário reenviar os mesmos bytes. Os
avisos do perfil `/4` continuam consultáveis. Os pares são alegações da fonte e
não alteram incidências.

### Indexar e revisar pares declarados por scanners

Novas importações OSV, Grype e Trivy indexam pares automaticamente. Para registros já
nos perfis OSV `/5`, Grype `/3` ou Trivy com `sauron.trivy-alias/1`, abra os avisos do arquivo e selecione
**Indexar pares preservados**; perfis anteriores exigem reenvio dos bytes
originais. O índice pode ser filtrado
por GHSA e abre uma revisão com justificativa e histórico, restrita ao arquivo,
ativo e pacote declarados. Confirmações expiram em dez minutos e reenvios
idênticos são idempotentes. Metadados ausentes ou divergentes bloqueiam novas
revisões; mudanças são sinalizadas no histórico. O índice não associa o pacote a
um software cadastrado nem cria equivalência global, incidência, EPSS ou KEV.
A tela exibe scanner, origem, escopo, data observada e o tipo de relação
extraída, para que a pessoa possa avaliar a procedência antes de decidir.

O hash do arquivo não autentica a origem, e os bytes originais do scanner não são
armazenados: a aplicação verifica a consistência com os metadados preservados,
não consegue revalidar o arquivo sem reenvio. Uma revisão não comprova que o
pacote está instalado.
No Grype `/3`, apenas relações explícitas entre o ID principal do match e um ID
em `relatedVulnerabilities` são preservadas; dois IDs relacionados não são
associados entre si. Campos inválidos ou acima dos limites são recusados, e a
presença de uma relação não prova equivalência. A própria [documentação do
Grype](https://oss.anchore.com/docs/guides/vulnerability/interpreting-results/)
descreve o uso de IDs relacionados; [um relato público do projeto](https://github.com/anchore/grype/issues/973)
exemplifica GHSA e CVE relacionados no mesmo match. Os avisos `/2` permanecem
consultáveis, mas a coleta de pares exige reenvio do arquivo.
Na ampliação para Grype passaram 84 testes em PostgreSQL descartável e 84 em
SQLite, com quatro casos específicos de PostgreSQL ignorados em SQLite. Os
novos casos usam dados sintéticos; o exemplo público Grype existente no projeto
não contém relações para esse cenário.
Um teste adicional adapta os campos essenciais do [relato público Grype
0.78.0 #1924](https://github.com/anchore/grype/issues/1924): GHSA-QWMP-2CF2-G9G6,
CVE-2022-40898 e pacote `wheel` 0.32.3. O JSON de teste envolve o recorte em uma
estrutura mínima construída para o ensaio; não é o relatório original completo.
O autor do relato descreve um possível falso positivo ligado ao pacote e à
distribuição. O teste verifica o vínculo declarado e não conclui aplicabilidade.
Com esse exemplo, passaram 18 testes Grype nos dois bancos descartáveis, com um
caso específico de PostgreSQL ignorado em SQLite.

No Trivy, o par decorre apenas de `VulnerabilityID` e um `VendorIDs` do mesmo
achado, nunca de dois IDs que apenas aparecem em `VendorIDs`. A implementação
do [Trivy](https://github.com/aquasecurity/trivy/blob/main/pkg/types/vulnerability.go)
expõe esse campo, e o [importador OSV do trivy-db](https://github.com/aquasecurity/trivy-db/blob/main/pkg/vulnsrc/osv/osv.go)
usa aliases nesse contexto. Isso não prova equivalência universal para todas as
fontes ou versões. O índice distingue alvos por SHA-256 quando há `Target` válido;
sem alvo informado, ocorrências com mesmo par e pacote não podem ser distinguidas.
Os metadados antigos exigem reenvio dos bytes originais para coleta dos pares.
Passaram 113 testes dos três scanners, identidade e backup nos dois bancos
descartáveis, com quatro casos específicos de PostgreSQL ignorados em SQLite.
Após ampliar o teste para os dois sentidos dos IDs, o caso dirigido passou nos
dois bancos. Os novos casos Trivy são sintéticos e não substituem homologação.
Exportações de inventário incluem agora relatórios e metadados de scanners,
aliases e revisões; trate esses dados conforme a sensibilidade da instalação.
No ensaio local passaram 78 testes de scanner, identidade e backup nos dois
bancos descartáveis, com três testes específicos de PostgreSQL ignorados em
SQLite. Após ampliar o contexto da revisão, oito testes dirigidos passaram em
PostgreSQL; em SQLite passaram sete testes dirigidos, com um ignorado por exigir
PostgreSQL, além do teste posterior de isolamento entre arquivos. O ensaio cobre
concorrência, reenvio, divergência, auditoria e backup lógico, não homologação.

### Revisar uma referência GHSA de SBOM

No índice, abra o GHSA desejado. Uma pessoa com permissões de escrita de
documentos pode classificar uma CVE citada pela fonte como equivalência
sustentada, não equivalente ou inconclusiva, sempre com justificativa. O sistema
verifica o hash do documento e a coerência do item e do índice antes de permitir
a revisão. A confirmação é ligada ao usuário e ao contexto, expira em dez minutos
e o reenvio idêntico não cria outra revisão. A auditoria registra autor, decisão,
contexto e hash da justificativa; o texto fica no histórico e no backup.

A revisão pertence ao aviso específico, ao componente e ao documento: não
comprova autenticidade da fonte, não cria equivalência global nem modifica
incidências, EPSS ou KEV. O histórico indica quando o contexto atual mudou ou
ficou indisponível. Sem CVE citada no documento, não há candidato para revisar
nesse fluxo. PYSEC continua sem revisão de alias neste fluxo. O backup lógico inclui o índice e as revisões; a recuperação integral
da instalação ainda exige arquivos e segredos externos.

Na validação local desta etapa, passaram 63 testes em PostgreSQL descartável
e 63 em SQLite (um teste de concorrência exclusivo de PostgreSQL foi ignorado
em SQLite). A primeira execução PostgreSQL revelou incompatibilidade de
`select_for_update` com junção opcional; o bloqueio foi limitado ao aviso e a
suíte foi repetida. Isso não substitui homologação com dados reais.
Os 104 testes dirigidos de documentos, identidade, backup e regressão passaram
em PostgreSQL e SQLite, com dois testes específicos de PostgreSQL ignorados em
SQLite. Após acrescentar casos de integridade e backup anterior à migração,
oito testes dirigidos passaram em ambos os bancos. A restauração exercitada
é lógica; arquivos externos e segredos não fazem parte dela.
Os demais importadores de
scanner têm contratos próprios. Trivy, Grype e OSV preservam GHSA por arquivo;
Trivy também guarda hash do alvo quando disponível. Os arquivos originais dos
scanners não são armazenados e detalhes adicionais exigem reenvio à análise.
Os testes de documentos, identidade de scanner e backup executaram 97 casos em
cada banco descartável: todos passaram em PostgreSQL; em SQLite, dois testes
específicos de PostgreSQL foram ignorados. O ensaio restaurou o conteúdo do
documento em SQLite a partir de backups feitos nos dois backends. Não demonstra
uma recuperação completa da instalação com arquivos e segredos externos.
No Grype, 60 testes de identidade e importação passaram em PostgreSQL e em
SQLite (três testes específicos de PostgreSQL ignorados). Depois, 15 testes do
módulo Grype cobriram paginação, registros antigos, separação por arquivo,
concorrência e restauração lógica: passaram nos dois bancos, com o teste de
concorrência ignorado em SQLite. Cinco testes de regressão de rotas passaram em
SQLite. Esses resultados não são homologação de fornecedor ou produção.
Na evolução OSV, 71 testes de OSV, Grype e identidade passaram em PostgreSQL e
em SQLite (três ignorados nesse último). Após adicionar a indicação do campo de
origem e o teste de separação entre arquivos, três testes dirigidos passaram nos
dois bancos. A origem `id` ou `alias` é uma declaração do arquivo, não uma
confirmação independente de equivalência.
Após adicionar GHSA ao Trivy, 84 testes de scanners e identidade passaram em
PostgreSQL e em SQLite (três ignorados em SQLite). A primeira tentativa em
PostgreSQL não executou testes: a checagem inicial observou o servidor antes
de ele aceitar TCP; a repetição aguardou `pg_isready -h 127.0.0.1` e passou.
Na versão `7b66dde`, mais 51 testes de procedência de arquivo, decisões,
histórico, comparação e regressão de rotas passaram nos dois bancos; um teste
específico de PostgreSQL foi ignorado em SQLite. As rotas externas de CVE/KEV
retornaram indisponibilidade esperada no ambiente sem rede durante esse ensaio.
O teste dirigido da fixture positiva Syft 1.6 passou nos dois bancos.
As fixtures oficiais de Trivy e Grype também passaram pelo fluxo separado de
observações em SQLite e PostgreSQL: prévia, importação e repetição preservaram
as CVEs esperadas sem criar ou modificar incidências. Isso não cobre os demais
formatos de observação com exemplos externos nem a integração com fornecedores.

A documentação oficial do [OSV-Scanner sobre saída JSON](https://github.com/google/osv-scanner/blob/main/docs/output.md)
apresenta a estrutura geral, que pode mudar; o commit fixado acima é a referência
da fixture exercitada. Faltam exportações reais autorizadas para cada ambiente,
revisão das demais versões e homologação externa. A ausência de uma fixture
real em determinado perfil não é substituída por um exemplo sintético.
