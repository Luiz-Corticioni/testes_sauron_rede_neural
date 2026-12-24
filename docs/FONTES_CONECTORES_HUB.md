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

## Ensaios locais

Em 24/12/2026, catálogo, histórico, diagnóstico e chamados foram exercitados
em SQLite e PostgreSQL descartáveis. Um servidor HTTP em loopback simulou
respostas válidas de Jira e GLPI, HTTP 400 e 503, JSON inválido e encerramento
da conexão. A tradução de endereço usada no teste restringe o destino ao
servidor local: não testa TLS, credenciais reais nem contratos de serviços em
produção. Testes separados verificam resultado incerto, ausência de reenvio,
permissões e registro humano. Os produtos e versões reais continuam sujeitos à
homologação autorizada.
