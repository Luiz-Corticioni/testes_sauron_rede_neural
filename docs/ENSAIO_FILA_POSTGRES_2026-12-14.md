# Ensaio local da fila e dos bancos — 14/12/2026

Esta execução utilizou dados de teste e não acessou o servidor universitário ou
um banco operacional. O código foi montado no contêiner de testes a partir do
repositório local; a imagem usada continha as dependências, não foi uma nova
construção da imagem de implantação.

| Verificação | Código testado | Resultado |
|---|---|---|
| Suíte Django integral em SQLite temporário, sem rede | `cf2776e` | 908 testes, sucesso; 19 ignorados |
| Fila: paridade sintética SQLite/PostgreSQL | `5c2a854` | Sucesso em quatro combinações de corte, fuso e limiares |
| Contrato do backtest e isolamento do ambiente | `cf5e6b2` | 5 testes, sucesso; Ruff aprovado |
| Suíte Django integral em PostgreSQL 16 descartável | `cf5e6b2` | 908 testes, sucesso; 4 ignorados |

O PostgreSQL não publicou portas, não usou volume persistente e foi removido
com sua rede após o ensaio. A comparação entre bancos utiliza a mesma fotografia
fictícia em quatro variações, não uma amostra representativa. Os testes que
simulam indisponibilidade de integrações também produzem mensagens de erro
esperadas nos logs.

Esses resultados não provam ausência de falhas nem homologam dados, carga,
recuperação, rede ou segurança do servidor real. A avaliação com usuários, o
histórico autorizado e a revisão independente do backtest continuam pendentes.
