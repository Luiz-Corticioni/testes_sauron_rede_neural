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
São apenas seis eventos, um único corte e uma única amostra aleatória; não há
base para comparar eficácia geral ou concluir equivalência. `dateAdded` é data
de inclusão no catálogo, não início da exploração. A ausência de inclusão não
é um rótulo negativo de exploração. O catálogo é seletivo, e uma fotografia
posterior pode ter correções ou exclusões que não foram registradas nesta
análise. As fontes não medem ativos instalados, exposição, detecção ou prejuízo.
O teste não representa a população de uma organização nem calibra o modelo
financeiro; faltam cortes adicionais e revisão metodológica independente.

## Reproduzir offline

Baixe os dois arquivos acima, confira os hashes e execute, a partir da raiz do
repositório:

```sh
python scripts/avaliar_epss_kev_publico.py epss-2025-01-01.csv.gz kev-2025-02-05.json --corte 2025-01-01 --orcamento 1000 --seed 42
```

O script não acessa rede nem o banco da aplicação. Não é uma importação para o
inventário. Para outros cortes é necessário obter fotografias correspondentes,
revisar fontes e avaliar sua disponibilidade histórica.
