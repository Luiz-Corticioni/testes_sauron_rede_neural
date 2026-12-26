# Carga sintética em Compose — 26/12/2026

Foram feitas duas sequências locais com o código `1ba7b3f`, cada uma em um
projeto Compose e banco PostgreSQL 16 descartáveis, com 100 contas fictícias.
Em cada sequência, 20 contas foram exercitadas em grupos de 10; após uma espera
de 40 segundos, as 100 contas foram usadas simultaneamente. Os contêineres,
volumes, contas e credenciais de ensaio foram removidos ao final.

A aplicação web usou os limites do Compose: uma CPU, 512 MiB, um worker e duas
threads Gunicorn. O agendador estava ativo; o PostgreSQL não tinha limite próprio.
O cliente rodou no Windows do mesmo computador, sem limite de CPU dedicado,
acessando uma porta dinâmica em `127.0.0.1`. O Docker reportou 20 CPUs e
8.191.332.352 bytes de memória disponíveis. A imagem usou cache de construção.
Cada jornada incluiu senha, TOTP, guia, API de ativos e conferência de acesso
administrativo; o inventário era vazio.

| Sequência | Usuários / concorrência | Jornadas concluídas | P95 da jornada | Duração total |
|---|---:|---:|---:|---:|
| 1 | 20 / 10 | 20/20 | 8,329 s | não preservada |
| 1 | 100 / 100 | 100/100 | 75,766 s | 76,00 s |
| 2 | 20 / 10 | 20/20 | 8,469 s | 15,95 s |
| 2 | 100 / 100 | 100/100 | 77,859 s | 78,06 s |

O [arquivo de agregados](resultados/carga-compose-alethion-2026-12-26.json)
contém a segunda sequência e o resumo parcial da primeira. A captura da primeira
saída foi truncada, por isso seus detalhes e a duração de 20 usuários não foram
registrados. O cliente utilizado tinha SHA-256 local
`e6061dc127fdf887a0f982c1b1da742f2b12ff8e290244e8cf238855712f8103`;
finais de linha em outros checkouts podem produzir hash diferente.

Na segunda rajada de 100, os P95 medidos no cliente foram 36,172 s para senha,
35,328 s para o GET do MFA e 35,016 s para o POST do MFA. Esses percentis não
devem ser somados e incluem espera fora do processamento da aplicação. Das 100
respostas de MFA, 44 chegaram no mesmo período TOTP e 56 atravessaram um período;
essa medição não identifica o instante exato da validação. O pico acumulado de
memória da web na segunda sequência foi 324.886.528 bytes, sem eventos `oom` ou
`oom_kill` registrados no cgroup.

As duas rajadas concluíram todas as jornadas, mas o tempo sob concorrência alta
foi elevado. Duas sequências não estabelecem capacidade sustentada nem a causa
da espera: não houve correlação por requisição com o tempo do worker, os recursos
físicos foram compartilhados e os mesmos usuários foram reutilizados dentro de
cada sequência. Não foram avaliados TLS, SMTP, rede institucional, múltiplos IPs,
dados representativos ou carga mista de importação e simulação. Próximos ensaios
devem correlacionar tempos de cliente e servidor e variar configurações em
rodadas repetidas antes de ajustar limites ou controles.

## Rodada instrumentada posterior

Com o código `9eec942`, um novo Compose descartável manteve uma CPU, 512 MiB,
um worker e duas threads, mas registrou método, rota, estado, duração do worker
e identificador efêmero apenas para correlação. Em 100 jornadas simultâneas,
95 concluíram e cinco retornaram ao formulário de MFA; o P95 de todas as jornadas
foi 78,781 s. As cinco respostas inesperadas chegaram dois ou mais períodos TOTP
após a geração do código. Isso é compatível com atraso, mas não identifica o
instante exato da verificação nem prova a causa de cada retorno.

Das 685 requisições medidas pelo cliente, 684 foram pareadas e uma foi marcada
inconsistente; três linhas de log não eram válidas para correlação. Para POST de
senha bem-sucedido, o P95 foi 34,906 s no cliente, 0,981 s no worker e 34,126 s
na diferença por requisição. Para o POST de MFA com retorno ao formulário, o P95
da diferença foi 37,596 s em apenas cinco amostras. Essa diferença pode incluir
cliente, transporte e espera antes do worker; não identifica uma fila específica.
Não se somam percentis de etapas distintas.

Os [agregados sanitizados](resultados/carga-instrumentada-2026-12-26.json) não
contêm contas, códigos ou identificadores individuais. Como a rodada terminou
com jornadas incompletas, o script encerrou antes de coletar o pico de memória.
Os registros individuais e recursos descartáveis foram removidos. Uma rodada
instrumentada isolada não comprova capacidade nem justifica reduzir a segurança
do MFA; é necessário comparar configurações e repetir os ensaios.

## Comparação exploratória com duas CPUs

Em outro projeto descartável, com o código `daaf520` (diferença documental em
relação à rodada anterior), o limite da web foi configurado para duas CPUs,
mantendo 512 MiB, um worker e duas threads. O Compose resolvido foi conferido;
não foi registrado um `docker inspect` do contêiner antes de sua remoção. Em uma
rajada instrumentada de 100 contas, todas as jornadas concluíram, com P95 de
36,938 s e duração total de 37,14 s. Na rodada de uma CPU, 95 concluíram e o P95
foi 78,781 s. Os ensaios foram sequenciais no mesmo computador, em bancos novos,
e cada configuração instrumentada teve apenas uma rodada.

Na configuração de duas CPUs, 699 das 700 requisições foram pareadas e uma foi
considerada inconsistente; duas linhas de log não foram reconhecidas. O P95 do
POST de senha foi 16,109 s no cliente, 0,460 s no worker e 15,804 s na diferença
por requisição. O pico acumulado da web foi 320.131.072 bytes, sem eventos
`oom` ou `oom_kill` observados. Os [agregados sanitizados](resultados/carga-instrumentada-2cpu-2026-12-26.json)
foram preservados; contas, códigos e logs individuais foram removidos.

Os resultados são compatíveis com menor espera quando há mais CPU disponível,
mas não demonstram causalidade nem garantem ausência de falhas. Recursos do
host variam, as amostras são limitadas e não houve carga sustentada ou dados
representativos. Repita em ordem alternada e com monitoramento antes de escolher
configuração; o Compose padrão e os controles de autenticação não foram alterados.
