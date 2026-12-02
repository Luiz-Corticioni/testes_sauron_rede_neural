# Paridade SQLite e PostgreSQL — 02/12/2026

Este relatório registra ensaios locais. Os testes reduzem riscos; não demonstram
equivalência absoluta, ausência de defeitos ou implantação no servidor real.

## Ambientes

- SQLite: suíte Django no Windows, com banco de testes temporário.
- PostgreSQL: PostgreSQL 16 em contêiner descartável, rede Docker isolada, sem
  porta de banco publicada e com conta sintética. A suíte usa conta que pode
  criar bancos de teste; isso não verifica todos os privilégios de uma conta
  operacional restrita. A conexão do laboratório usou `sslmode=disable` apenas
  nessa rede; não valida TLS do servidor de produção.
- O código de trabalho foi montado na imagem local de teste; a suíte inclui as
  mudanças locais ainda não enviadas ao GitHub.

## Evidências

- SQLite: 680 testes Django, zero falhas, 10 ignorados. A primeira suíte foi
  executada antes da adição dos dois testes PostgreSQL exclusivos da Aurora.
- PostgreSQL: os mesmos 680 testes Django, zero falhas, três ignorados. Os
  dois novos testes exclusivos da Aurora foram executados separadamente e passaram.
- Seis testes pytest independentes do banco passaram; 14 scripts JavaScript
  passaram. Eles não constituem teste comparativo de banco por si só.
- Novos testes em PostgreSQL transferiram as Auroras controlada e conturbada
  de SQLite, conferiram 50 ativos, ao menos 30 vulnerabilidades, cadeia de
  auditoria e igualdade das saídas de Monte Carlo com semente e parâmetros
  idênticos. As sessões não são transferidas pela ferramenta de migração.
- No navegador com PostgreSQL e Aurora conturbada: login e TOTP; cadastro de
  ativo e vínculo de CVE fictícios; Monte Carlo, câmera de topo e seleção de CVE
  atualizaram a superfície 3D. O navegador usou contêiner web de desenvolvimento
  em loopback; isso não valida a imagem de produção, TLS externo ou acesso remoto.
- Ao reiniciar o PostgreSQL e o web isolados, 51 ativos e 265 incidências
  continuaram presentes; a cadeia de 504 registros estava íntegra. A âncora
  estava ausente nesse ensaio e, portanto, não foi validada.
- O mapeamento Compose PostgreSQL para `10.0.99.150:2280` foi conferido por
  `docker compose config`, sem escuta na interface do servidor real.

## Limitações

O backup lógico deliberadamente exclui sessões e credenciais API; após uma
restauração, usuários precisam de nova autenticação e credenciais API devem ser
reemitidas. A migração SQLite → PostgreSQL de laboratório transfere credenciais
API, mas exclui sessões. Arquivos externos, chaves e âncoras exigem tratamento
separado. Algumas integrações são simuladas nos testes automatizados; SMTP real,
rede externa, permissões do servidor, tráfego de produção e procedimento de
troca/rollback ainda exigem homologação no ambiente autorizado.
