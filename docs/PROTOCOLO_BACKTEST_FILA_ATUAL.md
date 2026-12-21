# Protocolo proposto para avaliar a fila atual

O backtest histórico existente avalia uma estratégia anterior, não executa a
fila atual. Os arquivos públicos EPSS/KEV também não contêm o inventário e as
decisões necessários para reconstruir a fila de uma organização. Este protocolo
descreve um executor offline e os requisitos para uma avaliação com histórico real.

## Unidade e fotografia

A unidade deve ser a incidência (ativo e vulnerabilidade). Uma mesma CVE pode
afetar vários ativos; selecionar igual número de incidências não implica igual
esforço. Para cada corte, a fotografia precisa registrar data de observação e
data de disponibilidade de cada informação, ambas anteriores ou iguais ao corte.
O estado atual não substitui o histórico.

É necessário preservar identidade do ativo, vulnerabilidade e incidência;
estado, detecção, prazo, decisão pendente e exposição no corte; KEV e CVSS
disponíveis no corte; EPSS com valor, CVE, data, disponibilidade e vínculo com
a observação original; versão da política e limiares. Informações ausentes ou
posteriores não devem ser preenchidas com dados futuros. Identifique as fontes,
versões, extração e hashes sem publicar dados sensíveis.

A fila atual usa `timezone.localdate()` para prazo e data UTC para a janela
EPSS, além de data de detecção e ID para desempate. Um executor deve reproduzir
esses referenciais, inclusive nas fronteiras de dia, e preservar a versão do
código efetivamente avaliado.
As datas de detecção, prazo e EPSS têm precisão de dia: sozinhas não comprovam
em que horário do dia um dado foi conhecido. A disponibilidade da fotografia e
do EPSS até o corte é uma declaração separada, sujeita a revisão da fonte.

## Resultados e controles

Associe eventos posteriores aos ativos e CVEs de modo verificável, com cobertura
declarada até o fim da janela e extração posterior. Inclusão no KEV não é, por
si só, evento na organização; ausência de registro não prova ausência de
exploração. Informe universo, exclusões, dados faltantes, eventos por corte e
incidências selecionadas. Uma janela sem eventos tem cobertura indisponível.

Compare fila, CVSS, EPSS e seleção aleatória sobre a mesma população e o mesmo
orçamento; documente desempates e dados ausentes. Não atribua causalidade ou
independência entre incidências sem justificativa. Uma análise estatística deve
considerar CVEs repetidas, dependências e cobertura incompleta.

## Executor offline

O comando abaixo reconstrói a fotografia em um SQLite temporário e executa a
consulta real da fila com relógio controlado. Ele força a configuração do banco
temporário mesmo se `DATABASE_URL` estiver definida e recusa execução se a
conexão não corresponder ao caminho temporário. O diretório temporário é
removido ao encerramento normal; interrupções abruptas podem deixar resíduos.
Antes de configurar o Django, o processo descarta as variáveis `SAURON_*`,
`DATABASE_URL` e `NVD_API_KEY` herdadas e usa sua própria âncora temporária;
isso evita reutilizar configurações operacionais no ensaio. As variáveis do
processo que chamou o comando não são alteradas.

```sh
python scripts/backtest_fila_atual.py tests/fixtures/fila_atual_sintetica.json --orcamento 3 --seed 42
```

Para salvar, use `--saida resultado.json`; o comando não sobrescreve arquivos.
O JSON e a saída podem conter identificadores sensíveis. Proteja-os. A fixture é
inteiramente fictícia; seus resultados testam o funcionamento, não o desempenho.
O contrato `alethion.backtest-fila/1` usa a estrutura da fixture, no máximo
1.000 incidências e 10.000 eventos; timestamps exigem fuso. Uma única data de
disponibilidade é declarada para a fotografia completa, além das datas EPSS.
O contrato rejeita campos ausentes ou desconhecidos na raiz e nos registros,
para não aparentar considerar informações que o executor não processa.
O parser também recusa números fora da representação finita do processo.
O executor valida consistência declarada, mas não autentica fontes nem prova
quando cada campo esteve disponível. `observacao_coerente=false` reconstrói
EPSS sem vínculo de observação, equivalente para a regra da fila, mas não
reconstitui a natureza exata da inconsistência.
Para EPSS coerente, o banco temporário recebe percentil zero como preenchimento
técnico, pois a regra da fila não usa percentil. Ele não representa um valor
histórico e não é incluído como dado observado no resultado.

São aceitos os estados ABERTA, TRATAMENTO, MITIGADA, SUGERIDA, CORRIGIDA e
ACEITA. O aceite exige data e justificativa declaradas na fotografia. Para
satisfazer a relação obrigatória do banco temporário, o executor usa um ator
fictício local; ele não identifica nem comprova a autorização do aprovador
histórico. Esses campos não mudam a regra de ordenação da fila. O comparador CVSS usa maior nota e ID como
desempate; EPSS usa maior valor com observação coerente, mesmo se antigo, e
coloca ausência/incoerência por último; aleatório usa semente e universo
ordenado. A fila, por sua vez, exige EPSS recente e usa detecção e ID para
desempate. O orçamento tem custo igual por incidência: não representa tempo ou
dinheiro de correção. Eventos em incidências excluídas são contados à parte.
O resultado também informa quantas incidências elegíveis têm EPSS ausente,
incoerente ou coerente porém antigo, e quantas selecionadas em cada estratégia
não possuem EPSS comparável. A contagem é por incidência, não por CVE única.

A saída inclui as datas declaradas da fotografia e da cobertura dos eventos,
hash da entrada e de alguns arquivos em disco antes e depois,
Python, Django e política declarada; hashes não autenticam fontes ou código
carregado, não cobrem todo o ambiente e a versão declarada da política não é
verificada contra um registro histórico. O código atual é executado sobre a
fotografia. Os arquivos observados incluem o módulo de validação JSON, lido
após o processamento da entrada e antes da reconstrução. A lista também inclui
os arquivos de modelos de ativo, vulnerabilidade e incidência, configuração e
`requirements.txt`. O resultado também registra implementação Python, versão
SQLite e versões dos pacotes Django, asgiref, sqlparse e tzdata informadas pelos
metadados locais, distinguindo pacote ausente de leitura indisponível. A versão
de `tzdata`, quando presente, não comprova que ela foi usada em vez da base de
fusos do sistema. Os metadados não autenticam o código carregado. O hash do
arquivo de dependências indica o conteúdo em disco, não garante que as versões
instaladas correspondam a ele. Essa leitura não
abrange todos os arquivos ou dependências do processo. A fotografia e os hashes
não provam qual código estava carregado nem que ele rodava na data histórica.
Um teste compara a
ordem e as regras da mesma fixture sintética em SQLite e PostgreSQL, usando
quatro combinações de corte, fuso e limiares, inclusive na fronteira local de
dia e com EPSS antigo. Ele não comprova equivalência para outros dados,
ordenações locais ou versões dos bancos. A
reconstituição, proveniência e resultados exigem avaliação independente antes de uso real.
Não se afirma calibração, efetividade ou superioridade do produto.
