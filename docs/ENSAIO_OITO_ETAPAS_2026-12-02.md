# Ensaio das oito etapas — 02/12/2026

Ensaio em contêiner local com PostgreSQL 16 descartável, base de teste Django e
dados fictícios. Não houve acesso ao servidor institucional nem uso de dados de
produção. As baterias foram executadas na ordem abaixo; contagens podem incluir
testes também executados em outra etapa.

1. PostgreSQL, backup, restauração e implantação: 20 testes passaram. O ensaio
   de restauração cobre o formato cifrado da aplicação e usa SQLite intermediário;
   não substitui recuperação nativa operacional nem homologação no servidor.
2. Fila e filtros: 11 testes passaram.
3. Trivy, comparação, OSV e percurso: 19 testes passaram. A comparação de
   relatórios armazenados só aceita Trivy com um grupo de alvo explícito;
   relatórios legados, múltiplos grupos e OSV não são comparáveis nesse fluxo.
4. Priorização, EPSS e SSVC: 46 testes passaram. A fila mostra a regra vencedora
   e os sinais disponíveis; SSVC e criticidade de serviço não são termos da regra.
5. SBOM, documentos e procedência: 42 testes passaram, limitados aos perfis
   suportados e aos arquivos sintéticos usados pela suíte.
6. Grafo, cobertura e serviço: 81 testes executados, dois ignorados por condições
   da suíte. Relações descrevem evidências declaradas, não exploração real.
7. FAIR, cenários e Monte Carlo: 71 testes passaram. Resultados são condicionados
   às premissas e não estão validados empiricamente para uma organização real.
8. Relatórios e percurso: 11 testes passaram, cobrindo exportação, auditoria,
   CSRF, permissões e escape. O relatório técnico exporta até 200 itens sem os
   filtros da página. Validação com pessoas reais continua pendente; veja
   [o protocolo](VALIDACAO_DECISAO_SEGURANCA.md).

A imagem foi construída localmente, as migrações foram aplicadas na base
descartável e Gunicorn respondeu HTTP 200 em `/api/saude/`. Isso não comprova
acesso SSH, firewall, SMTP, desempenho, recuperação nativa ou operação 24h no
servidor real. Antes da implantação, conferir configurações, credenciais, backup,
restauração e conectividade na rede autorizada.
