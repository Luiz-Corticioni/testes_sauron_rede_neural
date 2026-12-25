# Fontes e conectores no hub

O catálogo mostra as opções acessíveis à conta e a configuração local. Para
quem possui também permissão de auditoria, apresenta o último evento auditado
de cada fluxo de importação disponível. O resumo é por fluxo, não por produto:
um evento de scanner pode ser de Trivy, OSV ou Grype. Um evento confirmado
registra a importação; não garante integridade da cadeia, cobertura, saúde atual
nem conectividade. Eventos antigos e algumas falhas podem não ter sido
registrados. Ausência de evento significa informação indisponível.

O histórico detalha eventos disponíveis e oferece nova prévia a quem tem
permissão. Não conserva o arquivo para reprocessamento; a pessoa deve reenviá-lo.
A última falha operacional é um sinal local separado da auditoria, que pode ser
sobrescrito ou perdido. Os perfis e limites estão na
[matriz de importação](CONTRATOS_IMPORTACAO_HUB.md) e em
[Wazuh offline](IMPORTACAO_WAZUH.md).

Jira e GLPI são configurações de envio manual de chamados. Um resultado de
envio incerto não é reenviado automaticamente; é possível registrar uma
verificação humana sem alterar o resultado original. A configuração habilitada
não garante credenciais válidas, conectividade ou operação do fornecedor.
Para quem tem as permissões de chamados, o catálogo apresenta a tentativa local
mais recentemente iniciada em cada provedor, seu estado e o horário da última
atualização. O link abre os registros da incidência para revisão. Uma tentativa
anterior pode ter sido atualizada depois da mais recente; esse resumo não é uma
lista completa nem uma consulta ao fornecedor. Falhas HTTP, conexão encerrada
e respostas inválidas são tratadas como resultado incerto, pois o Alethion não
tem confirmação independente de que o serviço não criou o chamado. Rejeição
de configuração ou autorização pode ocorrer antes de registrar uma tentativa.

## Observações offline e retenção

As importações de observações aceitam arquivos de até 2 MiB e até 5.000 itens,
conforme os [perfis disponíveis](CONTRATOS_IMPORTACAO_HUB.md). A identidade e
a versão da fonte são declaradas pela pessoa que importa. O arquivo original
não é retido nesse fluxo; uma nova prévia exige seu reenvio. Itens repetidos
com identidade e conteúdo equivalentes são reconhecidos; um conflito de
conteúdo para uma identidade existente faz o lote ser recusado. Em Wazuh, a
identidade usa os IDs de alerta e agente e a data de cada alerta é preservada;
nos demais perfis, a data observada declarada participa da identidade.

A política de observações usa 90 dias por padrão, contados do recebimento, e
pode ser alterada por pessoa autorizada. Registros fora do prazo deixam de ser
visíveis para revisão; a rotina de retenção remove ou minimiza conteúdo em
lotes e preserva referências mínimas, conforme o tipo de registro. A limpeza
depende da execução da rotina: ocultação por prazo não é prova de que todos os
lotes já foram processados. Backups e cópias externas têm retenção própria.
O perfil Wazuh é uma importação de arquivo, não uma conexão ou coleta contínua.

## Ensaios locais

Em 24/12/2026, catálogo, histórico, diagnóstico e chamados foram exercitados
em SQLite e PostgreSQL descartáveis. Um servidor HTTP em loopback simulou
respostas válidas de Jira e GLPI, HTTP 400 e 503, JSON inválido e encerramento
da conexão. A tradução de endereço usada no teste restringe o destino ao
servidor local: não testa TLS, credenciais reais nem contratos de serviços em
produção. Testes separados verificam resultado incerto, ausência de reenvio,
permissões e registro humano. Os produtos e versões reais continuam sujeitos à
homologação autorizada.
