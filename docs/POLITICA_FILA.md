# Política operacional da fila

A fila usa regras consultivas; não altera incidências nem substitui análise humana.
A política global permite revisar os limiares de EPSS (0 a 1) e CVSS (0 a 10),
com justificativa, autoria, data e registro de auditoria. A alteração exige as
permissões de leitura da fila e `configurar_politica_fila`. Após migrar o banco,
execute o comando de configuração de grupos previsto na instalação para atualizar
as permissões de gerentes existentes.

Na página da fila, uma pessoa autorizada acessa **Configurar política**, informa
os dois limiares e a justificativa e salva. Cada publicação cria uma revisão;
se outra pessoa publicar antes, o formulário precisa ser recarregado. A fila e
o relatório técnico mostram a revisão e a versão das regras usadas. Antes da
primeira publicação, utilizam os limiares da configuração do ambiente, identificados
como tal, sem revisão histórica dos valores anteriores.

Na versão `sauron.fila/2`, a primeira condição aplicável determina a ordem:
aprovação pendente, vínculo sugerido, prazo vencido, KEV em ativo declarado exposto,
KEV, EPSS recente acima do limiar, CVSS acima do limiar, acompanhamento. Empates
seguem a data de detecção e o identificador. EPSS só ativa sua regra se houver
CVE, valor e data correspondentes a uma observação vinculada, com data UTC de
hoje ou dos dois dias anteriores. Sem observação coerente ou com data fora da
janela, a fila ainda aplica as demais regras, como prazo, KEV e CVSS; ausência
de EPSS confiável não equivale a risco baixo. Isso não autentica a fonte nem
altera o cálculo numérico de risco.

A versão anterior `sauron.fila/1` usava valor e data sem exigir observação
coerente. Revisões de limiares registradas nessa versão continuam válidas e são
aplicadas pelas regras atuais, sem alterar os registros históricos. A interface
e o relatório distinguem a versão das regras em uso da versão em que a revisão
dos limiares foi registrada. A mudança de código pode alterar a posição na fila
sem uma nova publicação de limiares; resultados anteriores não são recalculados
ou preservados automaticamente. Revisões desconhecidas continuam bloqueadas.
Versões antigas da aplicação não reconhecem uma revisão de limiares publicada
como `sauron.fila/2`; após essa publicação, um retorno para código anterior pode
bloquear a fila. Considere isso no planejamento de rollback e preserve os dados
e a auditoria; não edite o histórico para contornar a incompatibilidade.

Mudanças afetam consultas posteriores; decisões antigas não recebem automaticamente
uma cópia da política vigente à época. A revisão apresentada no relatório identifica
a configuração usada para prepará-lo, não comprova que cada dado de origem esteja
correto. Uma versão de regras desconhecida ou uma política inválida bloqueia a
priorização para evitar resultados silenciosamente incorretos; é necessária uma
intervenção administrativa compatível e auditada para recuperar a operação.
