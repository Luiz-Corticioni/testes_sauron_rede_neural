# Hub: responsabilidades e contratos existentes

Este mapa descreve a organização do hub na evolução para Alethion. Os
nomes de áreas são agrupamentos conceituais: não são aplicações independentes,
plugins instaláveis ou serviços implantados separadamente. O produto continua
um projeto Django com persistência compartilhada. O catálogo e o cabeçalho usam
Alethion; identificadores técnicos, URLs e outros textos preservam nomes legados.
Os nomes e acessos por área estão no [guia dos módulos](GUIA_MODULOS_ALETHION.md)
e no registro `inventario/hub/modulos.py`; a autorização continua nas rotas.

É possível configurar [instalações PostgreSQL separadas](INSTANCIAS_SEPARADAS_POSTGRES.md)
com projetos Compose distintos. Isso cria implantações independentes, sem gestão
central de organizações ou isolamento entre empresas dentro da mesma aplicação.
O [contrato proposto para organizações](CONTRATO_ORGANIZACOES_HUB.md) descreve
as decisões e os testes necessários antes de oferecer esse recurso.

## Limites e responsabilidades observados

| Área | Entrada e arquivos principais | Saída, dados e limites |
|---|---|---|
| Identidade e auditoria | `aplicacao/autorizacao.py`, `infraestrutura/auditoria.py`, `models/historico.py` | Revalidação de permissões, bloqueio de escrita e registros auditados. A configuração de grupos é explícita. |
| Inventário e serviços | `models/ativos.py`, `models/servicos_negocio.py`, `aplicacao/servicos_negocio.py`, `aplicacao/cadastros.py` | Ativos e vínculos declarados; serviços apontam para um perímetro. Pertencimento não demonstra impacto real. |
| Documentos SBOM/VEX | `dominio/documentos.py`, `aplicacao/documentos.py`, `models/documentos.py` | Importação e reconciliação explícita; pode criar incidências **sugeridas** quando existem condições para vínculo. Isso é diferente da importação de scanner. |
| Relatórios de scanner | `aplicacao/scanner.py`, `scanner_osv.py`, `scanner_grype.py`, `comparacao_scanner.py`, `historico_scanner.py`, `models/scanner.py` | Relatórios e revisões ligados a ativo e contexto; não promovem automaticamente achados a incidências confirmadas. Perfis e limites aceitos são restritos. |
| Observações externas | `dominio/observacoes.py`, `aplicacao/observacoes.py`, `reconciliacao_ativo.py`, `retencao_observacoes.py`, `models/observacao.py` | Observações minimizadas e revisões; o perfil Wazuh é offline. Há promoção explícita de observação elegível a relação e reconciliação humana com ativos. |
| Vulnerabilidades e fila | `models/vulnerabilidades.py`, `models/incidencias.py`, `aplicacao/fila_decisoes.py`, `politica_fila.py` | CVEs e incidências; fila consultiva usa regras fixas e limiares versionados. Não equivale ao cálculo matemático de risco. |
| Investigação | `aplicacao/investigacoes.py`, `models/investigacao.py` | Trilha textual por incidência, com autoria. Referência textual não verifica ou armazena arquivo externo. |
| Grafos e cobertura | `dominio/grafo_relacoes.py`, `aplicacao/relacoes.py`, `cobertura.py`, `contexto_grafo_servicos.py` | Alcance estrutural em camada e escopo declarados, com evidências limitadas e interseção dos destinos exibidos com serviços. Não prova exploração nem interrupção. |
| Risco e finanças | `aplicacao/risco.py`, `montecarlo.py`, `montecarlo_v2.py`, `cenario_financeiro.py`, `fair.py` | Cálculo de risco, simulações e sensibilidade com hipóteses; modelos possuem escopos e limitações próprios. |
| Confiabilidade e relatórios | `aplicacao/estado_fontes.py`, `qualidade_dados.py`, `relatorio_tecnico.py`, `visao_executiva.py` | Resumos e exportações de dados existentes, sujeitos a permissões e limites; situação local não é prova de conectividade ou segurança. |
| Interfaces e operação | `web/urls.py`, `web/api_v1.py`, `cli_menus/`, `infraestrutura/backup.py` | Web, CLI e API de leitura usam lógica compartilhada. Backup lógico suporta PostgreSQL; há restauração direta em PostgreSQL descartável, sem homologação operacional em produção. |

Novas revisões que criam relações registram a versão da relação revisada;
o grafo alerta se a versão atual for diferente. Revisões anteriores à migração
não possuem essa fotografia: o aviso indica que a comparação por datas não
garante ausência de alterações. Atualizações diretas no banco que não alterem
a versão podem escapar dessa detecção; ela não substitui auditoria externa.

## Contratos internos encontrados

São funções Python existentes, não promessas de API pública estável. Alterar uma
assinatura ou migrar uma área requer revisar todos os consumidores e testes.

| Operação | Contrato atual | Efeito e precauções |
|---|---|---|
| Prévia de observações | `observacoes.preparar(formato, conteudo, fonte, versao, observado_em, confianca, usuario)` | Valida contexto, permissões e perfil habilitado; devolve itens normalizados, ignorados e hash do arquivo. |
| Importação de observações | `observacoes.importar(...)` | Persiste lote idempotente com regras de conflito e auditoria. A mesma identidade com conteúdo diferente é erro. |
| Leitura de scanner | `scanner.extrair_relatorio(conteudo, formato, observado_em)` | Analisa perfis Trivy, OSV ou Grype suportados. Os limites e estruturas de saída não são intercambiáveis com as observações. |
| Gravação e revisão de scanner | `scanner.gravar(...)`, `scanner.revisar(...)` | Gravam relatórios e revisões com autorização. Não aceitar uma ausência no relatório como prova de correção. |
| Fila e política | `fila_decisoes.consultar_fila(politica=None)`, `politica_fila.vigente()` e `publicar(...)` | O chamador pode obter a política uma vez e compartilhá-la com a consulta; publicação exige autorização, auditoria e base atual. |
| Investigações | `investigacoes.abrir(...)` e `registrar(...)` | Ações auditadas por incidência; não mudam seu estado. |
| Grafo | `relacoes.analisar_relacoes(...)` | Consulta autorizada, com seleção de escopo e limites de exibição. Um caminho é relação declarada, não comprovação de ataque. |
| Simulação | `cenario_financeiro.calcular_cenario(...)` e `analisar_sensibilidade(...)` | Trabalham com cenário e premissas declarados; simulação não altera inventário. Persistência de sensibilidade é operação separada. |

## Dependências e riscos da separação

* Os modelos Django estão reunidos em `inventario.models` e muitas áreas fazem
  consultas diretas entre domínios. Isso é acoplamento real; mover diretórios não
  cria isolamento de dados nem uma API própria.
* `observacoes` chama operações de `relacoes`; `cobertura` usa funções de
  `relacoes`, e `contexto_grafo_servicos` consome `cobertura`. Há imports locais
  para integração entre partes: qualquer extração exige verificar ciclos e
  permissão ao longo de toda a chamada.
* O serviço de documentos pode reconciliar dados e criar incidências sugeridas;
  o serviço de scanner e a importação de observações seguem outros fluxos.
  Uma interface comum não pode apagar essas diferenças.
* As APIs `/api/v1/` são consultas específicas e credenciais possuem escopos;
  não há cobertura equivalente para todas as ações da interface. Consultar
  `web/api_v1.py`, `api_credenciais.py` e a especificação da aplicação.
* Dados de fontes externas podem expirar ou ser eliminados por retenção. Cópias
  em texto, auditoria e backups têm políticas próprias e não desaparecem
  automaticamente com a observação original.

## Regras propostas para a próxima fase

1. Escolher um fluxo real de importação de cada vez; preservar formatos e efeitos
   existentes, com testes de contrato antes de reorganizar implementação.
2. Definir propriedades comuns apenas onde o significado coincide: origem,
   versão, datas, identificador, integridade, estado e itens ignorados. Campos
   específicos continuam específicos e a informação original não deve ser
   apresentada como verificada sem evidência.
3. Separar prévia, confirmação, persistência e eventual revisão humana. Repetir
   a autorização na gravação, prever repetição idempotente e falha auditável.
4. Tratar APIs externas como interfaces versionadas de compatibilidade explícita;
   não expor escrita ou credenciais adicionais sem desenho e testes próprios.
5. Para cada mudança, testar permissões, retenção, dados incompatíveis, falhas
   transacionais, backup/restauração quando o esquema mudar e ambos os bancos
   suportados. Avaliação humana e homologação no servidor permanecem pendentes.

### Primeiro contrato comum de scanner

`extrair_relatorio` devolve `ResultadoExtracaoScanner`, uma tupla nomeada com
`observado_em`, `achados`, `ignorados` e `assinatura`. Ela continua compatível
com o desempacotamento anterior em quatro valores. O formato e a identidade da
origem continuam sendo fornecidos pelo chamador; hashes, regras, datas e
normalização permanecem específicos de cada parser. Essa é uma interface Python
interna, não um contrato HTTP nem um modelo único para Wazuh. A padronização
dos metadados de origem, prévias, falhas e persistência segue pendente.

## Catálogo do hub

O catálogo inclui dois percursos de navegação: **Evidência até decisão** e
**Contexto até análise**. Eles apresentam etapas e links para funcionalidades
existentes, indicando as etapas indisponíveis à conta. São orientações, não um
executor de fluxo: não transportam o ativo selecionado, alteram registros,
criam decisões ou confirmam impacto automaticamente. Cada rota continua sendo
responsável por sua própria autorização. Os perfis aceitos para importação de
scanner são delimitados e incluem Trivy, OSV-Scanner e Grype.

O catálogo descreve cada perfil de scanner separadamente, com indicação de como
a data é obtida e se a comparação de relatórios existe. Nome, código e descrição
dos perfis ficam em `inventario/dominio/contrato_scanner.py`; o formulário e o
catálogo usam esse registro. Testes exercitam cada extrator com dados sintéticos.
O registro não é um sistema de plugins e não verifica instalações nem conexões
com essas ferramentas. A escolha no catálogo apenas pré-seleciona o formato;
prévia e confirmação continuam necessárias.

A página `hub/`, acessível pelo menu **Áreas do Alethion**, apresenta áreas e
integrações visíveis conforme as permissões da conta. Os estados de Wazuh, Jira e
GLPI refletem apenas a configuração local; a página não consulta os fornecedores
nem comprova conectividade, credenciais ou homologação. Scanner e observações
são apresentados como importações offline com escopo limitado. O catálogo não
executa integrações nem altera dados e não enumera áreas restritas ao usuário.
Cada área também possui uma página de navegação em `hub/area/<nome>/` e apresenta
somente os acessos autorizados. Uma área indisponível retorna 404. O registro
de acessos não substitui a autorização verificada pelas rotas de destino.

O histórico auditado de importações exige permissão de auditoria e filtra eventos
pelas permissões da fonte. Mostra eventos já registrados de importação e falhas
de scanner e observações. Falhas de scanner são registradas a partir desta
versão para formulários inválidos com arquivo, prévias processadas e gravação;
formulários sem arquivo e indisponibilidade da auditoria não aparecem. Se a chamada ocorrer dentro de
uma transação externa revertida, o evento também é revertido; não é um registro
independente de falhas. O mesmo limite vale para falhas de observações, cuja
auditoria também é de melhor esforço; a auditoria das importações bem-sucedidas
continua obrigatória e sua falha reverte a gravação. Não guarda arquivos para reprocessar.
Um diagnóstico operacional separado registra a última falha de cada fluxo em
`DATA_DIR/diagnostico_importacoes/{scanner,observacoes}.json`, além de aviso no
log. O sinal contém somente formato, etapa e horário; não inclui usuário, nome
ou conteúdo de arquivo, credenciais nem mensagens de erro. É gravado fora da
transação do banco e pode permanecer após rollback. A escrita usa trava e troca
atômica, mas não garante persistência em queda de energia ou de armazenamento.
O arquivo mais recente substitui o anterior e pode ser perdido ou alterado:
não integra a cadeia de auditoria nem comprova sua integridade. Falha ao gravar
esse sinal produz erro genérico no log e não bloqueia a operação original.
A visualização exige permissão de auditoria e leitura da fonte; sem banco ou
autenticação disponíveis, consulte os logs do ambiente por canal autorizado.
Formulários sem arquivo e falhas anteriores à instalação não geram sinal.
Proteja o diretório de dados e os logs; nos composes fornecidos, o driver Docker
limita os arquivos de log, mas outras implantações exigem rotação própria.
O diagnóstico sanitizado não altera outros logs do Django: erros operacionais
podem incluir detalhes da exceção e precisam de acesso e retenção controlados.
Sua leitura não substitui a verificação de integridade da cadeia de auditoria.
Quando a conta tem permissão de importar, a falha oferece um link para iniciar
uma nova prévia com um novo envio do arquivo; observações exigem importação
habilitada. O link não reenfileira nem reenvia dados automaticamente.

## Contexto na ficha de ativo

A ficha oferece a contas com permissão de importação um link que pré-seleciona
o ativo na entrada de scanner. O parâmetro é uma sugestão validada, não uma
gravação: a pessoa ainda fornece o relatório e confirma a prévia, que vincula
o ativo escolhido ao conteúdo. Alterar o ativo exige nova prévia.
A ficha também pode abrir a criação de um cenário financeiro com o ativo
pré-selecionado para quem possui as permissões do cenário. A seleção não cria
o cenário nem preenche premissas; custos, probabilidade e origem continuam
dependendo de declaração e revisão humanas. Parâmetros inválidos ou repetidos
não selecionam ativo, e o formulário submetido determina a escolha final.

A ficha reúne vínculos de incidências, procedência de documentos e scanners,
relações e cenários conforme as permissões. A seção de serviços consulta até 20
serviços cujos perímetros incluem o ativo; uma lista truncada é identificada na
tela. O link para investigações aparece em cada incidência somente com as
permissões correspondentes. Pertencer a um perímetro é uma declaração e não
confirma impacto nem indisponibilidade.

## Contexto na ficha de serviço

A ficha apresenta até 100 ativos, 50 incidências e 20 relatórios de scanner do
perímetro declarado, com avisos quando há mais registros. Uma incidência pode
ser aberta na fila com seleção exata e filtro do próprio serviço. Se o
perímetro mudar ou a incidência estiver corrigida, ela pode não aparecer na
fila; uma seleção vazia não demonstra que o registro deixou de existir. Essa
associação é declarada e não comprova impacto real no serviço.

## API de leitura

A API v1 já expõe consultas específicas com paginação limitada e permissões.
As consultas paginadas de ativos, inclusive ordenadas por risco, e de ativos por
vulnerabilidade enviam `Cache-Control: no-store`; os dados e seu acesso não
devem ser tratados como públicos. Algumas consultas aceitam credenciais com
escopos específicos; as demais continuam dependendo de sessão e MFA. A
especificação existente não implica cobertura de todas as ações da aplicação.

## Aceite desta etapa

Este documento é um inventário técnico inicial de responsabilidades e pontos de
acoplamento, revisável com os testes e com a experiência operacional. Não foi
realizada separação física de serviços nem prometida estabilidade das assinaturas.
As páginas de referência são [roadmap](ROADMAP_ATUAL.md),
[fontes](PAINEL_CONFIABILIDADE_FONTES.md), [Trivy](FLUXO_HUB_TRIVY.md),
[Wazuh](IMPORTACAO_WAZUH.md), [investigações](INVESTIGACOES.md) e
[política da fila](POLITICA_FILA.md).
