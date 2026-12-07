# Validação local da evolução — 07/12/2026

Os testes abaixo foram executados em containers descartáveis locais, com dados
de teste e rotinas sem rede. Não envolvem o servidor universitário nem validam
integrações externas em produção.

| Verificação | Resultado |
|---|---|
| Suíte Django completa com SQLite | 851 testes na suíte; sucesso, 16 ignorados. |
| Suíte Django completa com PostgreSQL | 851 testes na suíte; sucesso, 4 ignorados. |
| Risco esparso, auditoria numérica e explicabilidade após a correção do tipo da matriz | 15 testes em cada banco; sucesso. |
| Backup e restauração em PostgreSQL descartável | Suíte direcionada e ensaio de restauração concluídos; a restauração usa SQLite intermediário. |
| Testes JavaScript declarados no CI | Os 11 scripts terminaram com sucesso. |
| Pytest adicional do CI | 6 testes passaram; a cobertura exibida refere-se somente a essa suíte, não a todos os testes do projeto. |
| Contrato OpenAPI e Ruff fixado pelo CI | Validação concluída sem erros. |
| Imagem Docker | Construção concluída, `check --deploy` sem avisos e nenhuma migração pendente. A imagem anterior à correção numérica iniciou com banco SQLite descartável e respondeu HTTP 200 no endpoint de saúde. |

As suítes completas usaram o código até a integração SSVC da revisão `59a412e`;
durante a execução, o aviso de compatibilidade futura da matriz de exposição foi
corrigido em `6b513c8`. A correção foi então validada separadamente nos dois
bancos. Os resultados não são uma certificação de ausência de defeitos nem
comprovam a segurança da implantação ou o funcionamento de cada interface.

Permanecem necessários, entre outros, homologação do servidor e TLS, ensaio de
recuperação operacional em produção, validação das integrações externas e
avaliação por usuários com dados autorizados. Consulte [o roadmap](ROADMAP_ATUAL.md)
e [o ensaio de restauração](ENSAIO_RESTAURACAO_POSTGRESQL.md) para as limitações.
