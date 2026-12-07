# Ensaio local das entregas do hub — 7 de dezembro de 2026

## Escopo

Ensaios em contêineres locais descartáveis, sem rede externa nas rotinas e sem
acesso ao servidor universitário. Aplicação empacotada na imagem
`sauron-hub-qualidade:20261207`, construída a partir do código `3e022b9`;
os testes e o arquivo de CI foram montados separadamente porque a imagem de
distribuição os exclui. Dados, credenciais e bancos usados no ensaio são fictícios.

## Resultados

- SQLite: suíte completa com 808 testes, 14 ignorados e sem falhas, após montar
  `.github`. A primeira tentativa nessa imagem falhou por ausência desse diretório.
- PostgreSQL descartável: suíte completa executou 808 testes, com 4 ignorados e
  um erro porque `.github/workflows/ci.yml` não estava montado. Os cinco testes
  de não regressão foram repetidos com o diretório montado e passaram. A suíte
  completa PostgreSQL não foi repetida após corrigir o ambiente.
- Testes dirigidos em SQLite e PostgreSQL cobriram contratos, retenção,
  reconciliação, permissões, chamados e comparação financeira. O ensaio de
  backup cifrado restaurou a nova verificação de chamado em PostgreSQL e
  verificou a integridade da cadeia de auditoria.
- Em um contêiner descartável, a preparação aplicou migrações e compilou os
  templates; web e agendador iniciaram e o healthcheck completo passou. A
  rotina ficou parcial por falta de cache KEV, esperado nesse ensaio sem rede.

O aviso `FutureWarning` de SciPy no cálculo de risco apareceu nas duas suítes.
Os resultados não comprovam funcionamento para todos os dados, fornecedores,
cargas ou instalações. Não houve homologação com usuários, Jira/GLPI reais,
exportações reais de Wazuh ou servidor universitário neste ensaio.

## Implantação posterior

A funcionalidade de verificação de chamados acrescenta a migração
`0057_verificacaoticket`. Faça backup verificado e execute as migrações pelo
procedimento de implantação antes de usar a imagem atualizada. Consultas ao
provedor continuam manuais; uma declaração de verificação não reenvia chamados
nem prova que um chamado exista ou não exista.
