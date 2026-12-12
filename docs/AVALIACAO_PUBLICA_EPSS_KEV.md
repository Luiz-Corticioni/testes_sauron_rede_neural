# Experimento público: EPSS histórico e inclusões KEV

Executado em 12/12/2026 com dados públicos, **não com o inventário de uma
empresa**. A pergunta é limitada: entre CVEs com score EPSS no corte e sem
inclusão KEV registrada até esse dia, quantas das inclusões posteriores no
catálogo foram selecionadas pelo ranking EPSS e por uma amostra aleatória de
igual tamanho? Isso não avalia a fila do Alethion, CVSS, SSVC, custo de
correção, impactos financeiros ou exploração em uma organização.

## Fontes fixadas

- [Arquivo EPSS de 01/01/2025](https://raw.githubusercontent.com/empiricalsec/epss_scores/ca26ecd7b9b806badabd6aedffdc8c4472ce6e85/2025/epss_scores-2025-01-01.csv.gz),
  revisão `ca26ecd7b9b806badabd6aedffdc8c4472ce6e85`, SHA-256 do gzip
  `5a9bb9a956376c9520f6cb63fb27b883726412266e410b7ed567741392f996dc`.
  O cabeçalho declara modelo `v2023.03.01` e data 01/01/2025. A revisão no
  repositório é de 2026: ela fornece uma fotografia histórica declarada, mas
  não comprova, sozinha, quando aqueles bytes estiveram disponíveis em 2025.
- [Catálogo CISA KEV de 05/02/2025](https://raw.githubusercontent.com/cisagov/kev-data/11b9ef98d6fc6fbd2340e05437df896d928cc45d/known_exploited_vulnerabilities.json),
  revisão `11b9ef98d6fc6fbd2340e05437df896d928cc45d`, SHA-256
  `0f3437e826f52d16bcce4c2dad5571778c560d6d23a714aa9635d21546e7a90b`.
  A CISA mantém esse [espelho dos arquivos KEV](https://github.com/cisagov/kev-data).

A [FIRST explica as fotografias diárias e mudanças de modelo](https://www.first.org/epss/data).
Os hashes identificam os arquivos usados e não autenticam sua origem.

## Método e resultado

O corte é 01/01/2025; a janela é de 02/01 a 31/01/2025, inclusive. O
orçamento é de 1.000 CVEs e a semente aleatória é 42. O arquivo EPSS fornece
o universo inicial. Excluem-se as CVEs presentes no catálogo posterior com
`dateAdded` anterior ou igual ao corte; contam-se como eventos as inclusões
posteriores até o fim da janela. Empates de EPSS usam ordem alfabética. Os
arquivos são verificados quanto a data, contagem, duplicatas e valores inválidos.

| Medida | Resultado |
| --- | ---: |
| CVEs elegíveis na fotografia | 270.526 |
| Inclusões KEV na janela e no universo | 6 |
| EPSS: inclusões nas 1.000 selecionadas | 1 de 6 (16,7%) |
| Aleatório, semente 42: inclusões nas 1.000 selecionadas | 1 de 6 (16,7%) |
| Aleatório uniforme: inclusões esperadas analiticamente | 0,022 de 6 (0,37%) |

O valor esperado é `eventos × orçamento / universo`; é uma média teórica para
seleção uniforme sem reposição, não o resultado de uma seleção concreta. A
amostra com semente 42 é uma realização e, neste caso, ficou acima dessa média.
No primeiro corte são apenas seis eventos e uma única amostra aleatória; não há
base para comparar eficácia geral ou concluir equivalência. `dateAdded` é data
de inclusão no catálogo, não início da exploração. A ausência de inclusão não
é um rótulo negativo de exploração. O catálogo é seletivo, e uma fotografia
posterior pode ter correções ou exclusões que não foram registradas nesta
análise. As fontes não medem ativos instalados, exposição, detecção ou prejuízo.
O teste não representa a população de uma organização nem calibra o modelo
financeiro; faltam uma série de cortes mais ampla e revisão metodológica independente.

## Cortes adicionais exploratórios

Depois de observar o primeiro resultado, repetimos o procedimento em três
meses separados, com orçamento 1.000 e semente 42. A seleção dos meses não foi
pré-registrada; são resultados exploratórios. O código aceita timestamps EPSS
com fuso e exige que a data em UTC coincida com o corte.

| Corte | Universo | Inclusões KEV elegíveis | Selecionadas por EPSS | Aleatório, semente 42 | Aleatório esperado |
| --- | ---: | ---: | ---: | ---: | ---: |
| 01/04/2025 | 271.554 | 6 | 0 | 0 | 0,022 |
| 01/07/2025 | 283.081 | 10 | 3 | 0 | 0,035 |
| 01/10/2025 | 294.911 | 25 | 5 | 0 | 0,085 |

São janelas de 30 dias não consecutivas, com catálogos após cada janela.
O EPSS declarado nas três é `v2025.03.14`, diferente do modelo do primeiro
corte. Mudanças do modelo, poucos eventos, vieses do KEV e escolhas exploratórias
impedem generalizações ou inferência causal. Essas observações não estabelecem
qualidade da fila do Alethion e não dispensam avaliação independente.

Os arquivos EPSS adicionais vêm da mesma revisão do repositório indicada acima:

- [01/04](https://raw.githubusercontent.com/empiricalsec/epss_scores/ca26ecd7b9b806badabd6aedffdc8c4472ce6e85/2025/epss_scores-2025-04-01.csv.gz): `87d6744e6bc7b5e3b05095d60d69e3f01a475dcf7cd1f02bdc1f1562535a9530`.
- [01/07](https://raw.githubusercontent.com/empiricalsec/epss_scores/ca26ecd7b9b806badabd6aedffdc8c4472ce6e85/2025/epss_scores-2025-07-01.csv.gz): `fc9ffea6438f0ab87a337b45884330c899ac36313cd80c44a8632876d93966a9`.
- [01/10](https://raw.githubusercontent.com/empiricalsec/epss_scores/ca26ecd7b9b806badabd6aedffdc8c4472ce6e85/2025/epss_scores-2025-10-01.csv.gz): `d8a34baffdb8dedfe6c3ce06bb6763cbbb200d20afda7d1bb6259c3a426fe12b`.

Os catálogos KEV usados após as janelas são:

- [05/05](https://raw.githubusercontent.com/cisagov/kev-data/5201160912187ecbd51cd80f6836d7f947e5ed0b/known_exploited_vulnerabilities.json): `cb414e72c54a74753ebe8f8de3cbd78183e829f4795a0517554b87b8fa1e8896`.
- [05/08](https://raw.githubusercontent.com/cisagov/kev-data/0823e23218ec120ec492180fcf83b22e93df549b/known_exploited_vulnerabilities.json): `6aed271b58127232efedebd527da6aaadc04b6a4e10844420fdffd36dc54bc08`.
- [04/11](https://raw.githubusercontent.com/cisagov/kev-data/bc3f4ddd512db275f2ba9b0680dd5c45bc250211/known_exploited_vulnerabilities.json): `bf848151e55e814690bf02f58ad1be82e29660836d6058fe78decda451e8d5b0`.

## Reproduzir offline

Baixe os dois arquivos acima, confira os hashes e execute, a partir da raiz do
repositório:

```sh
python scripts/avaliar_epss_kev_publico.py epss-2025-01-01.csv.gz kev-2025-02-05.json --corte 2025-01-01 --orcamento 1000 --seed 42
```

O script não acessa rede nem o banco da aplicação. Não é uma importação para o
inventário. Para outros cortes é necessário obter fotografias correspondentes,
revisar fontes e avaliar sua disponibilidade histórica.
