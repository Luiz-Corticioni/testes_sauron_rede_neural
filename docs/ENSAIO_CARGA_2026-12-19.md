# Ensaio local de carga — 19/12/2026

O script `scripts/testar_carga.py` foi executado no código `a4b5c62`, com
dados sintéticos e banco descartável. A execução terminou às 18:21 UTC. O
[resultado completo](resultados/carga-2026-12-19.json) registra as etapas e
as contagens, sem credenciais ou dados organizacionais.

O código foi montado somente para leitura no container local
`alethion-qualidade-20261213:local`, imagem
`sha256:18fa6b8058a9c7b3fc496bd3482787054fcade0ec6c2569b74a51a15e59b8511`.
Foi executado com `--network none`, limite de quatro CPUs e 3 GB, em WSL2,
Python 3.12.16 e Django 5.2.20. O banco usado foi SQLite/WAL temporário; o
servidor WSGI de teste acessou apenas loopback, sem TLS. O número de CPUs
lógicas relatado pelo Python no JSON é 20 e não representa a cota do container.
`pip check` não encontrou incompatibilidades instaladas; a imagem local não
foi reconstruída a partir do Dockerfile neste ensaio.

| Etapa | Resultado | P95 observado |
|---|---|---:|
| Login por senha e TOTP, 100 fluxos, até 10 simultâneos | 100 concluídos | 4,26 s |
| Painel frio, 100 clientes | 100 respostas 200 | 3,67 s |
| Painel aquecido, 100 clientes | 100 respostas 200 | 3,89 s |
| API de risco, 100 clientes | 100 respostas 200 | 2,24 s |
| Administração, 100 clientes | 4 respostas 200 e 96 respostas 403 esperadas | 1,33 s |
| Quatro administradores escrevem e 96 usuários leem | 100 fluxos concluídos | 3,48 s |
| Escrita por 96 usuários sem permissão | 96 respostas 403 esperadas | 4,86 s |
| Rajada de senha, 100 clientes no mesmo IP | 82 respostas 302 e 18 respostas 429 | 9,62 s |

A rajada final testa somente a etapa de senha, não a conclusão de MFA. Os
429 são reportados separadamente e não contam como falha das etapas funcionais
do script. Esse resultado evidencia o efeito do limite sobre clientes com uma
origem compartilhada; não estabelece uma taxa típica de bloqueio. A auditoria
foi verificada como íntegra e o ensaio de cache após commit e rollback passou.

Trata-se de uma execução, sem aquecimento ou repetições suficientes para
comparação estatística; o painel aquecido foi mais lento nesta amostra. Os
tempos incluem operações HTTP locais e, conforme a etapa, vários pedidos por
fluxo. Não medimos consumo real de memória, latências de rede, proxy, TLS,
infraestrutura de produção, PostgreSQL sob essa carga, importações de scanner
ou simulações financeiras. Portanto não é teste de capacidade nem homologação
do servidor universitário.

Para repetir em ambiente isolado com as dependências instaladas, execute
`python scripts/testar_carga.py --saida carga-local.json`. Leia antes as
condições em [Validação reproduzível](VALIDACAO.md). Não use dados ou segredos
reais. Os números devem ser interpretados junto da configuração efetiva e dos
resultados completos de cada execução.
