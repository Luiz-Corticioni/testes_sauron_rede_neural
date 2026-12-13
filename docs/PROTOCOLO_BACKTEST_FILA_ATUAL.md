# Protocolo proposto para avaliar a fila atual

O backtest histórico existente avalia uma estratégia anterior, não executa a
fila atual. Os arquivos públicos EPSS/KEV também não contêm o inventário e as
decisões necessários para reconstruir a fila de uma organização. Este protocolo
prepara um experimento futuro; não é uma avaliação executada.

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

## Execução pendente

O executor deve utilizar a implementação real da fila em banco descartável,
com relógio controlado, e jamais modificar dados de produção. Testes sintéticos
devem abranger regras e precedências, datas, EPSS incoerente, eventos ausentes,
empates e múltiplos ativos por CVE. A fixture antiga não tem todos os campos
necessários. Ainda faltam o executor para a fila atual, revisão independente da
reconstrução e histórico organizacional autorizado. Não se afirma calibração,
efetividade ou superioridade do produto.
