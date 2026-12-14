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

O benchmark descarta configurações operacionais `SAURON_*`, `DATABASE_URL` e
`NVD_API_KEY` herdadas antes de inicializar o Django e usa diretório e âncora
temporários. O PostgreSQL só é escolhido com a opção explícita e a URL própria
do benchmark; o nome e a ausência de tabelas são verificados antes da carga.
Essas verificações não provam que o servidor escolhido é descartável: a pessoa
responsável deve conferir o destino e nunca informar a URL de produção.

## Inspeção do plano e redução de colunas

Em novo ensaio local com PostgreSQL 16 e 50 mil registros fictícios, foram
feitas 12 requisições sequenciais por caso antes e depois, sobre a mesma base,
com inspeção `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` da consulta de dados.
A mediana inclui o cliente de testes Django e sua captura de consultas; não
inclui rede ou TLS. O ensaio não é aleatorizado nem controla aquecimento ou
outros processos, portanto os números são indicativos, não garantias:

| Caso | Antes (ms) | Depois (ms) |
| --- | ---: | ---: |
| Nome comum | 106,80 | 55,62 |
| Cursor próximo do fim | 5,84 | 9,20 |
| Termo ausente | 75,39 | 58,06 |

A resposta agora seleciona somente ID da incidência, nome do ativo e
identificador da vulnerabilidade/CVE; o plano deixou de consultar a tabela de
observações EPSS. A busca comum e a ausente ainda percorreram 50 mil linhas;
no caso do cursor o PostgreSQL escolheu outro plano e o tempo aumentou nesta
medição. Não foram adicionados índices e os resultados não demonstram ganho em
todos os cenários. Cobertura real, concorrência e dados representativos ainda
precisam de avaliação antes de alterar índices ou estabelecer metas.

Para reproduzir, primeiro crie e preencha a base descartável de 50 mil registros
com o benchmark acima. Depois configure `DATABASE_URL` apontando para essa
mesma base e execute `python scripts/inspecionar_busca_montecarlo.py`. O script
exige PostgreSQL com nome exato `alethion_benchmark_descartavel`, consulta os
dados e cria sessões de teste; use somente uma base descartável. Ele preserva
apenas a `DATABASE_URL` informada e descarta as configurações operacionais
herdadas antes de inicializar o Django, usando diretório e âncora temporários.
O nome da base não prova que o servidor é descartável. Ele informa
medianas e nós dos planos sem imprimir a URL ou o conteúdo das consultas. Para
comparar versões, mantenha a mesma base, ambiente e script e execute cada
versão da aplicação separadamente; os planos podem variar entre execuções.

## Ensaio sintético de concorrência

O teste `tests.test_concorrencia_busca_montecarlo` usa PostgreSQL de teste,
quatro contas fictícias e cinco threads: 16 leituras da primeira página e
alterações repetidas no estado de uma incidência. Verifica HTTP, ordenação,
ausência de duplicatas por página, cursor e `no-store`. A alteração direta no
banco é apenas uma forma de gerar concorrência no ensaio; não representa o
fluxo auditado de tratamento. A barreira sincroniza o início, mas não garante
um intercalamento específico. Não há TCP, TLS, avaliação humana, medição de
latência ou garantia de fotografia consistente entre páginas.

Execute o teste com `DATABASE_URL` apontando para um PostgreSQL **de teste** com
permissão para criar e apagar o banco de testes do Django:

```sh
python manage.py test tests.test_concorrencia_busca_montecarlo
```

Em SQLite o teste é pulado. O ensaio não substitui testes de carga, validação
operacional ou observações de múltiplos usuários reais.
