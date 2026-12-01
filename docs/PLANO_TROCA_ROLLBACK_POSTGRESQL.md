# Plano para troca e retorno — revisão antes do servidor

Este roteiro prepara a operação, mas não é uma autorização de implantação nem
uma ferramenta de migração de produção homologada. Os comandos atuais de carga
e restauração são experimentais, limitados a banco de nome `sauron_migracao_*`
e destino dedicado; não remova suas salvaguardas para usá-los em produção.

## Antes da janela

1. Identificar host, responsável, versão/commit implantado, banco SQLite efetivo,
   arquivos WAL/SHM, serviços que escrevem, projeto Compose, volumes e portas.
   Registrar os caminhos e a configuração sem imprimir credenciais.
2. Inventariar arquivos, backups, âncoras de auditoria e cópias remotas, além de
   chaves HMAC/Fernet, chave Django, MFA, credenciais API, SMTP, FIRST e outras
   integrações. Preservar chaves de modo seguro e separado dos backups.
3. Definir uma janela, responsável por cada tarefa, duração máxima de parada,
   critérios de aceite, prazo para decidir pelo retorno e forma de comunicação.
4. Criar e restaurar cópia de segurança em local isolado e fisicamente separado;
   conferir integridade, cadeia, âncoras, usuários, MFA, dados e arquivos. O
   backup lógico não contém sessões, credenciais API e alguns limites; preserve
   o SQLite completo e defina o tratamento desses dados.
5. Provisionar PostgreSQL, contas separadas e privilégios apropriados; configurar
   persistência, monitoramento, backups, TLS, CA e `verify-full`. Exigir TLS no
   servidor, restringir acesso de rede e validar autenticação, hostname e CA.
   As contas e certificados do laboratório não são credenciais de produção.
6. Medir e ensaiar com volume, carga e limites de armazenamento representativos.
   Validar FIRST, SMTP, DNS, proxy HTTPS, certificados, firewall e monitoramento
   reais. A rota de saúde tem limite por origem: dimensionar o monitoramento.

## Ordem de uma troca ensaiada

1. Suspender web, agendador, CLI, integrações e outras escritas; confirmar que
   não há escritores e que a origem e seus arquivos estão identificados.
2. Fazer backup final consistente, preservar cópia íntegra do SQLite/WAL e dos
   arquivos e registrar ponto de corte, contagens e última âncora. Não copiar
   apenas o arquivo SQLite principal enquanto ele estiver ativo em WAL.
3. Preparar o banco de destino isolado e aplicar somente as migrações de esquema.
   Não executar seed e não iniciar web/agendador antes da carga e da conferência.
   O serviço Compose `preparar` executa `preparar_servidor` por padrão: esse
   comando chama `configurar_grupos` e pode criar grupos ou redefinir permissões.
   Portanto, o `up` completo antes da carga não satisfaz o requisito de destino
   vazio. Planejar a execução dos comandos individuais com o responsável.
4. Executar apenas procedimento de transferência homologado para esse ambiente.
   Verificar contagens, IDs, campos, relações, sequências, cadeia e âncoras; tratar
   deliberadamente sessões e credenciais. Conferir também arquivos fora do banco.
5. Aplicar os grants da conta operacional e revisar eventuais alterações de
   grupos antes de executar a preparação normal. Se forem criados registros de
   auditoria durante a preparação, validar a continuação da cadeia e preservar
   as âncoras sem sobrescrevê-las.
6. Iniciar os serviços em acesso restrito; validar login, MFA, permissões,
   cadastros, API, EPSS, Monte Carlo, MGM, rotinas, backup e saúde detalhada.
   Registrar os resultados e somente então liberar os usuários.

## Critérios de retorno e ponto sem reconciliação automática

Antes de aceitar escritas no PostgreSQL, uma falha na conferência permite manter
ou retomar o SQLite preservado, desde que arquivos, configuração e âncoras ainda
correspondam à origem e não haja divergência externa. Confirmar isso e validar o
serviço, em vez de presumir que uma troca de URL seja suficiente.

Depois da primeira escrita no PostgreSQL, o SQLite anterior não contém essa
alteração. Parar os escritores, preservar PostgreSQL e seus backups e inventariar
os eventos e arquivos produzidos após o corte. Definir com o responsável se
essas alterações serão reconciliadas, reaplicadas ou formalmente descartadas;
o Sauron não oferece hoje migração inversa nem reconciliação automática. A
auditoria e suas âncoras podem ter avançado: não apague ou reescreva âncoras
externas para ocultar a divergência. Documentar o ramo preservado e o método de
validação com o responsável antes de reabrir a aplicação.

Após a janela, acompanhar erros, conexões, espaço, filas, rotinas e backup;
programar teste de restauração, manter as cópias pelo prazo definido e somente
então avaliar a retirada da instalação antiga. Os ensaios locais e seus limites
estão em [ENSAIO_FINAL_MIGRACAO_POSTGRESQL.md](ENSAIO_FINAL_MIGRACAO_POSTGRESQL.md).
