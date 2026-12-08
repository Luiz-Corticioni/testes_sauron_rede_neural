# Validação local das áreas Alethion — 08/12/2026

Validação do código `6d09cff`, em containers locais descartáveis, com rotinas
sem rede. Não houve implantação no servidor universitário. Os relatórios
anteriores registram suas próprias versões e não certificam esta revisão.

| Verificação | Resultado |
|---|---|
| Suíte Django completa, SQLite | 866 testes na suíte, sucesso, 17 ignorados. |
| Suíte Django completa, PostgreSQL | 866 testes na suíte, sucesso, quatro ignorados. |
| Áreas, navegação e investigações | Testes dirigidos nos dois bancos; rotas das áreas e permissões foram exercitadas. |
| JavaScript | Os 11 scripts declarados no CI concluíram com sucesso. |
| Ruff e Bandit | Execução local sem falhas; Bandit apresentou avisos sobre anotações `nosec` existentes. |
| Docker e Django | Imagem construída; `check --deploy` sem avisos e `makemigrations --check` sem alterações. |
| Documentação | Referências locais dos documentos principais foram verificadas. |

Uma execução anterior misturou código carregado com templates alterados durante
o teste; outra identificou que o teste genérico de rotas não fornecia o novo
parâmetro `slug`. O teste foi corrigido e as suítes acima foram repetidas com o
código estabilizado. Os testes de serviço indisponível e de backups deliberadamente
inválidos produzem mensagens de erro e aviso esperadas nos logs.

Esses resultados não comprovam a segurança, a capacidade de produção ou o
funcionamento de integrações externas. A marca Alethion está em transição; parte
dos nomes técnicos e da interface ainda usa a identidade anterior. A recuperação
operacional, TLS, dados reais e validação por pessoas continuam pendentes. Consulte
o [roadmap](ROADMAP_ATUAL.md) e o [plano de troca de banco](PLANO_TROCA_ROLLBACK_POSTGRESQL.md).
