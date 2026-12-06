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

Na versão `sauron.fila/1`, a primeira condição aplicável determina a ordem:
aprovação pendente, vínculo sugerido, prazo vencido, KEV em ativo declarado exposto,
KEV, EPSS recente acima do limiar, CVSS acima do limiar, acompanhamento. Empates
seguem a data de detecção e o identificador. A recência de EPSS é limitada à data
atual e aos dois dias anteriores. As regras mantêm seu comportamento anterior;
esta entrega versiona os limiares, não permite reordenar regras nem modifica o
cálculo numérico de risco.

Mudanças afetam consultas posteriores; decisões antigas não recebem automaticamente
uma cópia da política vigente à época. A revisão apresentada no relatório identifica
a configuração usada para prepará-lo, não comprova que cada dado de origem esteja
correto. Uma versão de regras desconhecida ou uma política inválida bloqueia a
priorização para evitar resultados silenciosamente incorretos; é necessária uma
intervenção administrativa compatível e auditada para recuperar a operação.
