# ADR 019 — Remediação com evidência e efeitos externos explícitos

Status: implementado com limitações; 22/11/2026.

## Contexto

Uma CVE ausente de um scan não comprova correção, e a criação de chamados em
outros sistemas não participa da transação do banco do Sauron. Um timeout pode
ocorrer depois de o destino aceitar a criação. Repetições automáticas podem criar
chamados duplicados, inclusive quando o primeiro resultado for desconhecido.

## Decisão

1. Comparar uma observação Trivy revisada com outro relatório do mesmo alvo,
   fonte e versão declaradas; registrar sugestão sem alterar a incidência.
2. Preservar o fluxo de decisões, permissões, prazo e aprovação existente.
3. Manter adaptadores externos desativados por padrão. Após autorização e
   confirmação explícita, gravar e auditar `ENVIANDO` antes da chamada; registrar
   `CRIADO` ou `INCERTO` em outra transação. Não reenviar automaticamente.
4. Emitir inicialmente apenas OpenVEX `fixed` com CVE, produto exato e evidência
   de decisão concluída. Validar contra esquema oficial local e auditar o hash.

## Consequências

A transação não pode assegurar entrega exatamente uma vez entre bancos e serviços
independentes. Falha de processo ou do banco pode deixar o estado em `ENVIANDO`;
`INCERTO` inclui falhas anteriores ou posteriores à criação. A solução privilegia
evitar duplicatas e requer consulta e reconciliação manual no destino. Uma única
tentativa por incidência/provedor limita ciclos futuros. O adaptador GLPI exige
token de sessão já criado e não o renova. Sem homologação real, a compatibilidade
com configurações específicas de Jira e GLPI é desconhecida.

Respostas JSON com campos duplicados, constantes não finitas explícitas ou
valores fora da representação finita do processo são rejeitadas. Como o chamado pode ter sido criado antes da resposta inválida, o
resultado permanece `INCERTO` e não é reenviado automaticamente.
Um teste local do transporte cobre redirecionamentos HTTP 301, 302, 303, 307 e
308 e verifica que a requisição não chega ao destino. Ele usa loopback e uma
credencial fictícia; não valida TLS ou um provedor real. Os adaptadores exigem
HTTPS para a configuração do serviço.

Para tentativas `INCERTO`, uma pessoa autorizada pode registrar o resultado de
uma consulta manual, com justificativa e identificador quando encontrado. É uma
declaração humana auditada: não consulta o provedor, não modifica o estado nem
libera nova tentativa. A busca sem resultado não comprova inexistência. Desde
12/12/2026, o registro também é permitido para `ENVIANDO` sem atualização por
pelo menos cinco minutos, sem alterar o estado: o processo pode ainda estar em
andamento e uma resposta posterior pode modificar o estado do chamado. A
declaração registra apenas o que foi observado naquele momento.
As verificações permanecem no banco e em backups; evite segredos e dados pessoais.
Na tela da incidência, a última verificação declarada é resumida. Um envio sem
atualização por pelo menos cinco minutos recebe um aviso consultivo; o limite é
um critério operacional para chamar atenção, não uma prova de timeout ou falha,
e não muda o estado nem executa chamadas ao fornecedor.

O esquema OpenVEX não valida o mérito, a autoria real ou o sigilo da evidência.
A comparação também depende de afirmações do operador sobre escopo e origem. Não
se traduzem aceites, mitigações ou simulações em correções comprovadas.
