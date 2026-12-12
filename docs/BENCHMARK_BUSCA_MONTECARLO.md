# Medição sintética da busca Monte Carlo

Em 12/12/2026, a rota de busca foi medida localmente com 10.000 e 50.000
ativos e incidências fictícios, uma vulnerabilidade e páginas de até 25 itens.
O cliente de testes Django enviou dez requisições sequenciais por caso, sem
TCP, TLS ou concorrência. As duas medições por tamanho ocorreram em containers
locais, com SQLite temporário e PostgreSQL 16 descartável. Os números abaixo
são medianas em milissegundos, não metas nem limites garantidos.

| Banco | Incidências | Nome comum | Cursor perto do fim | Termo ausente |
| --- | ---: | ---: | ---: | ---: |
| SQLite | 10.000 | 4,55 | 4,88 | 10,06 |
| PostgreSQL | 10.000 | 30,93 | 6,66 | 21,51 |
| SQLite | 50.000 | 4,20 | 4,23 | 33,50 |
| PostgreSQL | 50.000 | 134,71 | 9,32 | 87,91 |

O maior tempo incluiu a primeira chamada, com aquecimento de código e
bibliotecas: cerca de 577 a 705 ms conforme a execução. O experimento usou
nomes homogêneos, apenas uma vulnerabilidade sem CVE e nenhuma atualização simultânea;
não é teste de carga ou representação de dados reais. Não foram medidos
planos de execução, impacto de índices, segurança de concorrência, nem
infraestrutura universitária. Assim, esses resultados não justificam instalar
extensões ou garantir desempenho em produção; avalie planos, dados e carga do
ambiente autorizado antes de adicionar índices textuais específicos.

Para repetir SQLite em banco temporário:

```sh
python scripts/benchmark_busca_montecarlo.py --quantidade 10000
```

Para PostgreSQL, crie previamente um banco **vazio e descartável** chamado
`alethion_benchmark_descartavel`, forneça sua URL na variável
`SAURON_BENCHMARK_POSTGRES_URL` e use `--postgres-descartavel`. O script recusa
outro nome e bancos que já tenham tabelas. Ele migra e preenche o banco: a
remoção posterior fica a cargo do responsável pelo ambiente descartável. Não
forneça a URL de produção. Pode-se escolher `--quantidade 50000`.
