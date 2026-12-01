# Etapa 2 — ensaio local de backup e restauração

Em 30/11/2026 foi ensaiado o backup lógico cifrado da cópia local de
`aurora-data`, não da instalação de produção. A origem foi lida em modo somente
leitura e copiada para arquivo temporário pela API de backup do SQLite, que
considera o banco ativo em WAL. O ensaio usou diretório isolado, uma chave Fernet
temporária e a chave de auditoria do ambiente local de desenvolvimento.

Resultado do ensaio concluído:

* Verificação da cadeia da cópia de origem: 153 registros íntegros; âncoras
  externas não foram verificadas.
* Backup lógico cifrado criado e restaurado para novo SQLite isolado. O processo
  existente de restauração também verificou a cadeia antes de publicar a cópia.
* No banco restaurado, `quick_check` retornou `ok` e `foreign_key_check` não
  apontou violações. As contagens das 56 tabelas consideradas coincidiram.
* As quatro tabelas deliberadamente excluídas do backup lógico — sessões,
  limites de login, credenciais API e limites de origem API — ficaram fora da
  comparação. O backup também limpa dados temporários do dispositivo de e-mail.
* Cópias temporárias e chave de teste foram descartadas após o ensaio. Não foi
  produzido um backup persistente nem uma cópia externa nesta etapa.

As comparações de contagem não comprovam igualdade campo a campo, funcionamento
de login/MFA ou restauração de arquivos externos. A primeira tentativa do ensaio
restaurou os dados, mas a limpeza temporária falhou porque a conexão de teste
permaneceu aberta; a pasta foi removida e o ensaio repetido com conexões fechadas,
terminando sem erro.

## Pendente para a instalação operacional

1. Identificar o host, banco e volumes efetivamente em uso, incluindo WAL,
   arquivos operacionais, âncoras e cópias externas.
2. Preservar as chaves reais de auditoria e backup em local seguro e separado;
   não utilizar a chave temporária deste ensaio.
3. Planejar pausa de escrita ou usar mecanismo de snapshot consistente; nunca
   copiar somente o arquivo SQLite ativo presumindo que contém todo o WAL.
4. Criar backup cifrado persistente e cópia fora do servidor, incluindo uma
   estratégia para itens fora do backup lógico e arquivos externos relevantes.
5. Restaurar em ambiente isolado com as chaves reais, testar integridade, cadeia,
   âncoras e funcionalidades e comparar os dados com a origem.

O teste local não constitui backup recuperável da produção. A restauração atual
gera SQLite, e a restauração diretamente para PostgreSQL ainda será implementada.
