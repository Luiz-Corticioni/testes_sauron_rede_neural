# Carga variável e retorno do MFA — 22/12/2026

Este ensaio usou o código de aplicação `49e3fbf` e um cliente sintético em
desenvolvimento, com as opções de quantidade e concorrência. O servidor e o
PostgreSQL eram descartáveis, em rede interna e sem portas publicadas. O
servidor usou uma CPU, 512 MiB, um worker e duas threads; o cliente separado,
duas CPUs e 512 MiB. PostgreSQL 16.16 não recebeu limite próprio. Assim como no
[ensaio de perfil Compose](ENSAIO_CARGA_PERFIL_COMPOSE_2026-12-22.md), não se
trata de uma implantação integral do Compose nem de dados organizacionais.

| Contas e concorrência | Resultados | P95 do fluxo | Agregados |
|---|---|---:|---|
| 10 contas, grupos de 5 | 10 concluídos | 4,57 s | [JSON](resultados/carga-postgres-10-2026-12-22.json) |
| 20 contas, grupos de 10 | 20 concluídos | 8,50 s | [JSON](resultados/carga-postgres-20-2026-12-22.json) |
| 100 contas simultâneas | 91 concluídos; 9 retornos HTTP 200 do MFA | 89,99 s | [JSON](resultados/carga-postgres-100-menores-2026-12-22.json) |
| As mesmas 100, em grupos de 10 após espera | 100 concluídos | 8,25 s | [JSON](resultados/carga-postgres-100-grupos10-2026-12-22.json) |
| As mesmas 100 simultâneas, com medição de janelas | 100 concluídos | 85,45 s | [JSON](resultados/carga-postgres-100-janelas-2026-12-22.json) |

Os resultados esperados exigem senha, TOTP, acesso ao guia e autorização da área
administrativa. Na rajada com nove retornos ao formulário, o P95 dessas nove
requisições MFA foi 39,27 s no cliente. Em seguida, nove dispositivos
sintéticos registravam uma falha de verificação e 76 dos demais apresentavam
desvio TOTP ajustado para -1 período. Após aguardar e repetir em grupos de dez,
os 100 acessos passaram e todos os dispositivos estavam com desvio zero e sem
falha acumulada. Isso descreve uma sequência sintética, não o estado de contas
reais.

Correção: o guia exige login e MFA pelo middleware global, apesar de a view não
ter decorador próprio. A afirmação anterior de que era público estava incorreta.
A checagem administrativa era adicional; os resultados históricos não incluíram
a consulta explícita à API de ativos acrescentada posteriormente. Portanto não
são diretamente comparáveis em duração ou número de requisições aos ensaios com
o cliente atualizado.

Na última rajada, o cliente instrumentado contou períodos de 30 segundos entre
a geração do código e o recebimento da resposta: das 100 respostas HTTP 302,
33 atravessaram zero períodos e 67 atravessaram um; nenhuma atravessou dois.
O cliente não registra códigos ou horários individuais, e essa contagem não
identifica o instante exato da verificação. A rajada com nove falhas foi feita
antes dessa instrumentação; portanto não é possível afirmar que cada falha foi
causada por expiração. O padrão é compatível com sensibilidade ao atraso, mas
exige investigação controlada e repetida.

O cliente usado nos quatro primeiros ensaios tinha SHA-256 dos bytes locais
`b5ed693d30fc50b5ba357ec8b448f7fbba6c607d03131b0124749658e87a69c0`; o da
última medição tinha
`efb2469a1d3e46af92a10e891a1426383fc90be3024be2ad694f95fedac5732b`.
Final de linha em outro checkout pode alterar esses hashes. Entre execuções
com contas repetidas houve espera superior a 35 segundos, mas banco, cache,
contas e recursos físicos foram compartilhados. Não são amostras independentes
nem um experimento controlado para comparar configurações. Com 10 amostras o
P95 é o próprio máximo observado.

O pico cumulativo do cgroup da aplicação, incluindo preparação e todas as
rajadas, foi de 330.838.016 bytes (315,5 MiB), sem eventos `oom` ou `oom_kill`.
A auditoria foi verificada como íntegra sem âncora externa. Não foram testados
TLS, SMTP, proxy, carga de negócio, múltiplos IPs ou o servidor universitário.
Os dados e a variabilidade observada não justificam reduzir a segurança do MFA
ou alterar os limites de produção sem novos ensaios.

## Ajuste posterior do ensaio local — 26/12/2026

A porta fixa `2230` estava ocupada em uma tentativa posterior; o Compose de
ensaio não iniciou e seus recursos descartáveis foram removidos. O override
agora aceita `SAURON_CARGA_PORT`; `0` solicita uma porta dinâmica ao Docker.
Consulte a porta publicada com `docker compose port sauron 8000` usando os
mesmos arquivos e projeto de ensaio, confira que o endereço é `127.0.0.1` e
informe o número ao cliente com `--porta`. O padrão permanece `2230`, e o
cliente aceita apenas portas válidas em loopback. Não aponte o cliente para uma
instalação existente; a preparação continua exigindo banco vazio e contas
fictícias. Nove testes dirigidos passaram em Windows e Linux com SQLite.
