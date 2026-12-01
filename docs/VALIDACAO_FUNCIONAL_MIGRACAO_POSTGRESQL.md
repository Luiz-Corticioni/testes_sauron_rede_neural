# Validação funcional após migração — 01/12/2026

O ensaio usou uma cópia local da Aurora transferida para PostgreSQL descartável
e um backup fictício restaurado em banco de testes. Não houve acesso ou mudança
no servidor operacional. As verificações HTTP usaram o cliente de testes Django;
elas não equivalem a uma inspeção visual em navegador.

## Base migrada e conta operacional

Com a role PostgreSQL restrita `sauron_app`, foram conferidos 30 ativos,
8 vulnerabilidades, 32 incidências, 8 observações EPSS e a cadeia de auditoria.
Em transação revertida ao final, foram executados login com senha, TOTP e CSRF,
abertura de inventário, vulnerabilidades, Monte Carlo e caso MGM, consulta ao
histórico EPSS, simulação de demonstração, cálculo MGM e edição de ativo. A
auditoria permaneceu íntegra. Após rollback, permaneceram 30 ativos,
32 incidências, 8 observações e 153 registros de auditoria, sem usuário criado
para o ensaio. A cadeia foi verificada sem validar âncoras externas.

Em teste automatizado separado, a Aurora sintética foi migrada de SQLite para
PostgreSQL com usuário, grupo, dispositivo TOTP e credencial API. O teste usou
o usuário migrado para login real por senha e TOTP, verificou as páginas, negou
o inventário a usuário sem permissão e comparou os resultados `antes` e `depois`
da simulação com a mesma semente nos dois bancos. Também simulou uma resposta
EPSS atualizada sem rede: a atualização e o Monte Carlo com EPSS responderam com
dados informados. A fonte FIRST real não foi consultada nesse ensaio.

Na restauração de backup sintético, login e TOTP do usuário restaurado e acesso
ao inventário e Monte Carlo foram verificados. Sessões e credenciais API são
omitidas pelo backup e não foram recuperadas; os usuários precisam se autenticar
novamente e as credenciais API, se necessárias, devem ser emitidas novamente.

## Idade dos dados EPSS

Na cópia da Aurora, as oito observações EPSS eram de **27/11/2026**. Em
01/12/2026 estavam fora da janela de dois dias exigida para uso na simulação
normal: o Sauron informou 32 incidências pendentes e não calculou perdas com
esses dados. A simulação de demonstração funcionou com probabilidades hipotéticas
e não usa EPSS. A resposta EPSS atualizada usada no teste foi fictícia; antes de
uma apresentação que use EPSS real, atualize a fonte e confira a data e o
resultado no ambiente autorizado.

## Testes e limites

* 27 testes dirigidos de migração, restauração, Monte Carlo, MGM e MFA passaram
  em PostgreSQL; posteriormente, os testes de migração e restauração foram
  repetidos com o fluxo de autenticação após restauração.
* 124 testes de EPSS, demonstração, relações, API, cenários, cobertura e
  concorrência passaram em PostgreSQL, com três ignorados.
* O teste final de migração passou com atualização EPSS fictícia e negação de
  acesso a usuário sem permissão. Os testes JavaScript de cálculo, interação 3D
  e fallback WebGL também passaram.
* 22 testes dirigidos passaram em SQLite, com dois exclusivos de PostgreSQL
  ignorados. O aviso sobre `staticfiles` nos testes com bind mount não apareceu
  no ensaio funcional com a imagem construída e seus estáticos.

Os testes PostgreSQL automatizados usam uma conta administrativa para criar e
limpar o banco de testes; o fluxo descrito acima na base migrada também foi
executado com a role restrita. Faltam validar a integração FIRST real, envio de
e-mail, TLS, navegador, tráfego e volumes representativos, restauração operacional
e os arquivos, segredos e âncoras externos do servidor. Isso não certifica todas
as funcionalidades nem elimina a necessidade de ensaio de troca e rollback.
