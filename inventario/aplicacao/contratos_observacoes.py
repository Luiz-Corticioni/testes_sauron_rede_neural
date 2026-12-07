"""Descrição consultiva dos perfis offline, sem executar ou alterar importações."""

PERFIS = (
    {'formato': 'trivy', 'entrada': 'JSON SchemaVersion 2 com Results; Target não vazio em grupos com achados',
     'identidade': 'Hash do alvo, CVE e pacote', 'campos': 'CVE, pacote, versão e hash do alvo'},
    {'formato': 'grype', 'entrada': 'JSON com lista matches; use fonte distinta por alvo, pois o alvo não é preservado',
     'identidade': 'CVE e pacote', 'campos': 'CVE, pacote e versão'},
    {'formato': 'openvas', 'entrada': 'CSV: IP, Port, Port Protocol, NVT OID e CVEs',
     'identidade': 'Host, plugin, porta, protocolo e CVE', 'campos': 'Identidade e severidade declarada'},
    {'formato': 'nessus', 'entrada': 'CSV: Host, Port, Protocol, Plugin ID e CVE',
     'identidade': 'Host, plugin, porta, protocolo e CVE', 'campos': 'Identidade e severidade declarada'},
    {'formato': 'glpi_csv', 'entrada': 'CSV: ID, Name e Type',
     'identidade': 'Tipo e ID externo', 'campos': 'ID externo, nome e tipo'},
    {'formato': 'glpi_json', 'entrada': 'Lista JSON com id, name e itemtype',
     'identidade': 'Tipo e ID externo', 'campos': 'ID externo, nome e tipo'},
    {'formato': 'firewall', 'entrada': 'JSON com lista rules e perfil de regras documentado',
     'identidade': 'ID da regra', 'campos': 'Regra de permissão, ativos declarados, escopo, protocolo e porta'},
    {'formato': 'wazuh', 'entrada': 'Alerta JSON, lista JSON ou NDJSON com perfil de alerta documentado',
     'identidade': 'IDs do alerta e do agente', 'campos': 'IDs de alerta, agente e regra, nível e data'},
)
