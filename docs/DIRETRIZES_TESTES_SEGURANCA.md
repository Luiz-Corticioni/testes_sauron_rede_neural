# Diretrizes de regressão de segurança

Cada defeito confirmado deve receber um teste que reproduza a falha antes da
correção, verificando o resultado observável e os efeitos persistidos. Quando
houver concorrência, execute também o caso em PostgreSQL com transações e
conexões independentes. Casos dependentes de serviços externos ou de usuários
devem indicar explicitamente quando usam simulação ou não foram homologados.

## SEG-LOGIN-001 — conclusão concorrente de tentativas

**Severidade:** média. **Estado:** corrigido nesta etapa. **Local:**
[`concluir` em `limites_login.py`](../inventario/infraestrutura/limites_login.py).
No commit anterior `7c2a6ba`, o sucesso removia o registro compartilhado do par;
o teste de regressão reproduziu a remoção de uma falha simultânea.

**Problema confirmado:** antes desta correção, a conclusão bem-sucedida removia
o registro inteiro de tentativas para uma conta e origem. Uma falha concorrente
já contabilizada podia desaparecer com ele. Isso enfraquecia o limite nessa
janela, sem demonstrar por si só comprometimento de conta.

**Regra de teste:** um sucesso só desconta sua própria reserva; falhas e outras
reservas concorrentes permanecem contabilizadas. Repetir uma conclusão ou
concluir uma reserva de janela antiga não altera contagens atuais. Os testes
`tests.test_limites_compartilhados` verificam esses casos e o percurso web;
`tests.test_postgres_concorrencia.ConcorrenciaPostgres.test_login_simultaneo_sucesso_nao_apaga_falha`
usa duas conexões reais ao PostgreSQL. O MFA e seus limites continuam sendo
verificados por suas próprias suítes.

A correção registra identificadores efêmeros de reservas pendentes. Uma falha
continua contabilizada até a janela expirar, mesmo que outra tentativa seja
bem-sucedida; isso pode manter uma conta temporariamente limitada após falhas
anteriores. A conclusão acrescenta uma transação curta ao processamento do
login. A migração `0063_limite_login_reservas` preserva os contadores legados;
reservas antigas sem identificador não são descontadas e expiram normalmente.
Atualizações precisam aplicar a migração antes de iniciar a nova versão, seguindo
o procedimento de backup e atualização já documentado. Não misture processos de
versões antigas e novas durante a troca, pois versões antigas ainda podem usar
o comportamento anterior.

Esses testes reduzem o risco de regressão no caso coberto, mas não demonstram
resistência a ataques distribuídos, garantias do proxy ou segurança completa do
login. Os testes locais não substituem a homologação no servidor autorizado.

## SEG-LOGIN-002 — promoção com sessão MFA legada

**Severidade:** média. **Estado:** corrigido nesta etapa. **Local:**
[`SessaoEMFAMiddleware`](../inventario/seguranca_mfa.py). Uma sessão que já
possuía MFA por e-mail, mas não tinha o marcador de privilégio da sessão, podia
receber permissões elevadas sem nova verificação. O cenário foi reproduzido
em teste antes da correção; ele pressupõe uma sessão legada já autenticada e a
promoção posterior da conta.

**Regra de teste:** uma sessão com fator e-mail só mantém acesso privilegiado
quando o marcador registra explicitamente que a verificação ocorreu já com
privilégios. Ausência ou valor diferente de `True` exige nova verificação. O
teste `tests.test_politica_acesso.PoliticaAcesso.test_sessao_email_legada_sem_marcador_exige_mfa_se_usuario_ja_promovido`
cobre o caso; as suítes de MFA verificam o funcionamento das verificações atuais.
Sessões antigas de contas privilegiadas autenticadas por e-mail podem precisar
refazer o segundo fator após a atualização.

## SEG-LOGIN-003 — custo de senha com segundo fator bloqueado

**Severidade:** média, com impacto potencial de disponibilidade para quem já
possui uma sessão de primeiro fator. **Estado:** corrigido nesta etapa. **Locais:**
[`views_mfa.py`](../inventario/web/views_mfa.py) e
[`mfa_email.py`](../inventario/aplicacao/mfa_email.py). O código verificava a
senha antes de identificar que o dispositivo não existia ou já estava bloqueado.

**Regra de teste:** uma tentativa dirigida a fator inexistente ou bloqueado não
deve executar a verificação custosa de senha. A elegibilidade é consultada antes
do cálculo e o estado é conferido novamente sob transação antes de aceitar o MFA.
Os testes `test_totp_bloqueado_ou_inexistente_nao_calcula_hash_de_senha` e
`test_email_bloqueado_ou_sem_dispositivo_nao_calcula_hash_de_senha` cobrem os
dois métodos. Os testes `test_totp_bloqueado_apos_previa_nao_e_aceito` e
`test_email_bloqueado_apos_previa_nao_e_aceito` cobrem bloqueio entre a consulta
preliminar e a transação. A verificação preliminar não impede que requisições simultâneas
passem por ela antes do bloqueio; ela não substitui limites de infraestrutura.

## SEG-LOGIN-004 — identificador TOTP Unicode inválido

**Severidade:** baixa, com possibilidade de erro interno em uma requisição de
MFA autenticada. **Estado:** corrigido nesta etapa. **Local:**
[`views_mfa.py`](../inventario/web/views_mfa.py). Um caractere aceito por
`isdigit()` nem sempre é aceito por `int()`. O identificador agora exige dígitos
ASCII antes da conversão; o teste de dispositivo inexistente inclui esse caso e
verifica resposta controlada sem cálculo de senha.

## SEG-LOGIN-005 — orientação após falha TOTP

Uma falha de MFA pode decorrer de senha, dispositivo, código ou espera; a
interface não identifica qual deles ocorreu. A mensagem orienta aguardar e
utilizar um código novo, sem alterar tolerância, bloqueio ou verificação. O teste
`test_falha_totp_orienta_novo_codigo_sem_revelar_causa` exige a mesma mensagem
para senha incorreta, código incorreto e dispositivo inexistente, e confirma que
nenhum segundo fator é registrado na sessão. Essa orientação não elimina a
espera observada sob carga nem demonstra a causa de cada rejeição.

## SEG-LOGIN-006 — registros criados após bloqueio por origem

Uma origem que atingiu o limite de contas distintas deve ser rejeitada antes
da criação dos registros de par e de usuário. O teste
`test_origem_bloqueada_nao_cria_registros_para_nomes_adicionais` verifica que
novos nomes bloqueados não aumentam a tabela de limites. A verificação continua
protegida pela mesma trava transacional compartilhada. O bloqueio ainda registra
eventos de auditoria e não substitui controles de tráfego na infraestrutura.

## SEG-LOGIN-007 — revogação da sessão do terminal após troca de senha

**Severidade:** média. Uma sessão de terminal já autenticada continuava a
autorizar operações após uma troca administrativa de senha. A cada operação
protegida, o terminal agora compara a credencial de sessão produzida pelo
Django no login com a do usuário atual; se mudou, encerra a sessão. O teste
`test_cli_troca_de_senha_revoga_sessao_autenticada` usa senha e TOTP reais em
conta sintética e verifica que uma leitura autorizada passa a ser negada depois
da troca. Operações já iniciadas não são interrompidas retroativamente.

Referência: [Django — invalidação de sessão após troca de senha](https://docs.djangoproject.com/en/5.2/topics/auth/default/#session-invalidation-on-password-change).

## SEG-LOGIN-008 — limite na reautenticação do terminal

**Severidade:** média para um terminal com sessão aberta. Antes, a solicitação
de senha para operações sensíveis aceitava tentativas ilimitadas sem consultar
o limitador do login. Agora usa as mesmas reservas persistentes e compartilhadas
da origem `terminal-local`; uma falha continua contabilizada mesmo após uma
tentativa posterior bem-sucedida. O bloqueio pode afetar outras sessões locais
da mesma conta por até 15 minutos; o limite de contas por origem também é
compartilhado pelas sessões locais. Isso não substitui proteção física do terminal.

Os testes `test_cli_reautenticacao_limita_verificacoes_de_senha` e
`test_cli_reautenticacao_correta_preserva_falha_anterior` verificam bloqueio
antes do cálculo de senha e preservação das falhas. O MFA permanece necessário.
Referência: [OWASP — autenticação e limitação de tentativas](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#login-throttling).

## SEG-LOGIN-009 — alteração de conta durante reautenticação no terminal

**Severidade:** média. Entre a verificação de senha e a conclusão do MFA, uma
troca de senha ou retirada de permissão podia não ser percebida antes da
autorização da operação atual. Após validar o MFA, o terminal consulta novamente
a conta ativa e verifica a credencial e a permissão da operação. Os testes
`test_cli_reautenticacao_recusa_troca_de_senha_durante_mfa` e
`test_cli_reautenticacao_recusa_permissao_revogada_durante_mfa` simulam essas
alterações no intervalo. Isso reduz a janela observada; não torna atômicos a
verificação e todos os efeitos da operação subsequente.
