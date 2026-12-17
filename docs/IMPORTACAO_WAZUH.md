# Importação offline de alertas Wazuh

O perfil `wazuh` aceita um objeto JSON, uma lista JSON ou NDJSON com um alerta
por linha, até 2 MiB e 5.000 alertas. É uma importação offline: não conecta ao
Wazuh, não coleta logs automaticamente e não executa respostas. A estrutura
foi baseada na [documentação de integração do Wazuh](https://documentation.wazuh.com/current/user-manual/manager/integration-with-external-apis.html)
e em [um exemplo de alerta](https://documentation.wazuh.com/current/user-manual/capabilities/command-monitoring/command-output-analysis.html).
Os testes usam exemplos sintéticos; ainda não há homologação com exportações
de uma instalação Wazuh real.
Em 12/12/2026 foi acrescentado um teste sintético com a estrutura e o formato
de fuso do exemplo de [alerta journald publicado pela documentação Wazuh](https://github.com/wazuh/wazuh-documentation/blob/fb44bef6c8f3cbf3e13cd58accc4ca558fdea127/source/user-manual/capabilities/log-data-collection/journald.rst).
Os valores e identificadores do teste são fictícios. Ele verifica NDJSON e
minimização, sem demonstrar compatibilidade com uma instalação em operação.

## Campos e limites

Cada alerta deve conter `id`, `timestamp` com fuso, `rule.id`, `rule.level`
inteiro entre 0 e 15 e `agent.id` numérico em texto. IDs de regra e agente
precisam ser textos numéricos; o ID do alerta aceita letras, números, ponto,
dois-pontos, hífen e sublinhado. IDs e campos fora desse perfil são recusados.

O Sauron guarda apenas os IDs do alerta, agente e regra, nível da regra e data
do alerta normalizada em UTC, com a precisão temporal suportada pelo Python e
PostgreSQL. Não guarda `full_log`, IP, nome de agente, descrição ou campos
adicionais do arquivo. Os IDs podem continuar sensíveis e não identificam, por
si sós, um ativo do inventário. A origem e a versão são declarações do usuário;
a versão informada não é verificada contra o Wazuh. O contrato interno de
observações é `sauron.observacao/1` e não corresponde à versão do produto.

## Utilização

1. Um administrador deve habilitar `SAURON_IMPORTACAO_OBSERVACOES_ENABLED` e
   conceder as permissões de observações necessárias após revisar a retenção.
2. Exporte um conjunto autorizado de alertas e use um identificador estável para
   a fonte e a versão. No campo de data, informe a data da coleta com fuso,
   posterior ou igual à de cada alerta e não futura. O horário de cada alerta,
   e não a data da coleta, é salvo como data observada.
3. Selecione `WAZUH`, faça upload e confira a prévia. Reenvie o mesmo arquivo e
   contexto para confirmar. Os arquivos não são enviados a serviços externos.
4. Revise os alertas em Observações. Um alerta é um resultado de regra, não prova
   de comprometimento e não cria nem altera incidências ou relações.

A identidade considera a fonte, o ID do alerta e o ID do agente. A reimportação
dos mesmos dados minimizados é idempotente mesmo com outra data de coleta; se
os campos preservados, a versão ou a confiança mudarem para a mesma identidade,
o lote é recusado para revisão. Mudanças em campos descartados, como `full_log`,
não são comparadas. A retenção de observações e seus limites continuam vigentes.

Os testes cobrem minimização, datas, recusa de conteúdo inválido ou conflitante,
reimportação, prévia, confirmação, revisão e ausência de alteração de incidências.
Não há correlação automática com ativos, detecção contínua, envio de comandos,
sincronização com API ou garantia de compatibilidade com todos os formatos Wazuh.

## Reconciliação humana de ativo

Na ficha de um alerta Wazuh, pessoas com leitura de ativos e permissões de
revisão de observações podem abrir **Revisar possível associação a ativo**,
informar o código do ativo e registrar confirmação ou rejeição com justificativa.
Confirmação exige ativo ativo ou em manutenção. O alerta deve estar dentro da
retenção e ter sido observado nos últimos 90 dias.

A tela mostra até 20 decisões anteriores para observações visíveis da mesma
fonte declarada e do mesmo ID de agente. Elas são apenas pistas: IDs podem ser
reutilizados, e a fonte é informada manualmente. Podem existir decisões
conflitantes; confirme a identidade e o período por evidência independente. A
decisão vale para a observação e o ativo escolhidos, registra autor e evento de
auditoria e não atualiza o ativo, não associa automaticamente outros alertas,
relatórios Trivy ou incidências e não altera o grafo.

Se as 20 decisões exibidas contiverem confirmações vigentes para mais de um
ativo considerando a decisão mais recente por observação e ativo, a tela alerta
que o identificador pode ter sido reutilizado ou as decisões podem divergir.
Ela mostra o horário observado de cada alerta. Essa verificação cobre apenas os
registros exibidos e dentro da retenção; a ausência do aviso não demonstra que
o histórico inteiro está livre de conflitos. Datas diferentes não provam por si
sós reutilização nem tornam qualquer decisão verdadeira.

Na ficha da observação, pessoas com as permissões de reconciliação veem até 20
ativos, com a decisão mais recente ainda dentro da retenção para cada um. Se
também tiverem permissões de serviços e cobertura, veem até 50 vínculos dos
ativos confirmados exibidos aos perímetros atuais de serviços. São vínculos
declarados, não uma prova de impacto; a composição pode ter mudado desde o
alerta. Uma rejeição posterior deixa de incluir o ativo nessa lista de serviços.
Se a mesma observação tiver confirmações para mais de um dos ativos exibidos,
a ficha pede revisão da identidade. O aviso não declara qual associação está
correta e não cobre ativos que estejam fora do limite exibido.

Decisões e justificativas são eliminadas após o prazo de retenção, contado de
sua criação, em lotes. A observação pode expirar antes da decisão; nesse caso,
a decisão deixa de aparecer entre as pistas mas permanece até seu próprio
prazo. Backups e a cadeia de auditoria possuem retenção e cópias próprias;
não inclua segredos ou dados pessoais desnecessários nas justificativas.
