# Cenários de demonstração Aurora

A Aurora é uma empresa fictícia. Seus ativos, endereços, configurações, dependências, correções e evidências de correção são simulações: não correspondem a um levantamento de uma organização real. Os produtos, versões afetadas e CVEs foram associados a avisos públicos dos fabricantes. Algumas falhas dependem de módulos ou configurações específicas, indicados nas observações de cada incidência e no catálogo `inventario/aplicacao/aurora_cves.json`.

Cada cenário contém **50 ativos lógicos** (dispositivos ou serviços), 32 CVEs distintas, 264 incidências históricas e três CVEs presentes no catálogo KEV consultado. A fotografia do EPSS e do KEV é de **30/11/2026**; CVSS é a pontuação base disponível no NVD quando o catálogo foi preparado. A inclusão no KEV não prova que a Aurora tenha sofrido um ataque. EPSS é uma estimativa de probabilidade de exploração na internet nos próximos 30 dias, não a probabilidade de comprometimento de um ativo específico.

| Cenário | Abertas | Em tratamento | Corrigidas | Premissas |
|---|---:|---:|---:|---|
| Conturbado | 206 | 58 | 0 | Todas as versões simuladas são afetadas pelas CVEs associadas, com maior exposição. |
| Controlado | 32 | 0 | 232 | Atualizações hipotéticas em 43 ativos; sete permanecem com risco residual interno. |

As versões corrigidas são verificadas apenas em relação às CVEs selecionadas; isso não garante que estejam atualizadas, suportadas ou livres de outras vulnerabilidades. Correções e aprovações são fictícias. O grafo de dependências e seus pesos também são hipóteses.

## Utilização

Em um inventário vazio, escolha **Aurora conturbada** ou **Aurora controlada** no dashboard. Também é possível usar:

```bash
python manage.py seed_demo --cenario-aurora conturbado
python manage.py seed_demo --cenario-aurora controlado
```

Cada comando requer um inventário vazio. Para comparar os dois, use bancos de demonstração separados; o carregamento não sobrescreve o inventário existente. Os comandos antigos de demonstração continuam disponíveis.

No Monte Carlo, o modo hipotético não é ativado automaticamente nesses cenários: a aplicação utiliza observações EPSS disponíveis e atuais de acordo com suas regras. Quando a fotografia ficar antiga, atualize os dados pela integração FIRST ou selecione explicitamente o modo hipotético. Uma fotografia antiga não é apresentada como atual.

## Produtos e versões simuladas

| Quantidade | Produto | Versão afetada | Versão corrigida para as CVEs selecionadas |
|---:|---|---|---|
| 8 | Cisco Catalyst 9300 / IOS XE | 17.9.3 | 17.9.4a |
| 8 | Palo Alto Networks PA-3220 / PAN-OS | 10.2.8 | 10.2.8-h3 |
| 10 | Apache HTTP Server | 2.4.50 | 2.4.54 |
| 8 | PostgreSQL Server | 13.2 | 13.13 |
| 5 | NGINX | 1.18.0 | 1.22.1 |
| 5 | Huawei S12700 / VRP | V200R010C00 | V200R010C00 com V200R010SPH017 |
| 6 | PostgreSQL libpq | 13.2 | 13.13 |

## Catálogo de CVEs

EPSS é mostrado em porcentagem. Os nomes dos grupos correspondem aos identificadores no arquivo de catálogo; cada CVE liga à ficha NVD e o arquivo contém também a referência do fabricante, o vetor CVSS, condições de exploração e dados KEV.

| CVE | Grupo | Tipo | CVSS base | EPSS | KEV |
|---|---|---|---:|---:|---|
| [CVE-2021-42013](https://nvd.nist.gov/vuln/detail/CVE-2021-42013) | apache | RCE | 9.8 | 99.964% | Sim |
| [CVE-2021-44224](https://nvd.nist.gov/vuln/detail/CVE-2021-44224) | apache | INFO | 8.2 | 82.295% | Não |
| [CVE-2021-44790](https://nvd.nist.gov/vuln/detail/CVE-2021-44790) | apache | RCE | 9.8 | 96.527% | Não |
| [CVE-2022-22719](https://nvd.nist.gov/vuln/detail/CVE-2022-22719) | apache | DOS | 7.5 | 11.683% | Não |
| [CVE-2022-22720](https://nvd.nist.gov/vuln/detail/CVE-2022-22720) | apache | OUTRA | 9.8 | 18.496% | Não |
| [CVE-2022-23943](https://nvd.nist.gov/vuln/detail/CVE-2022-23943) | apache | RCE | 9.8 | 10.240% | Não |
| [CVE-2022-26377](https://nvd.nist.gov/vuln/detail/CVE-2022-26377) | apache | OUTRA | 7.5 | 18.247% | Não |
| [CVE-2022-28614](https://nvd.nist.gov/vuln/detail/CVE-2022-28614) | apache | INFO | 5.3 | 4.754% | Não |
| [CVE-2022-28615](https://nvd.nist.gov/vuln/detail/CVE-2022-28615) | apache | INFO | 9.1 | 5.909% | Não |
| [CVE-2022-29404](https://nvd.nist.gov/vuln/detail/CVE-2022-29404) | apache | DOS | 7.5 | 6.062% | Não |
| [CVE-2022-30556](https://nvd.nist.gov/vuln/detail/CVE-2022-30556) | apache | INFO | 7.5 | 5.051% | Não |
| [CVE-2022-31813](https://nvd.nist.gov/vuln/detail/CVE-2022-31813) | apache | AUTH | 9.8 | 3.084% | Não |
| [CVE-2021-32027](https://nvd.nist.gov/vuln/detail/CVE-2021-32027) | postgres | RCE | 8.8 | 1.990% | Não |
| [CVE-2021-32028](https://nvd.nist.gov/vuln/detail/CVE-2021-32028) | postgres | INFO | 6.5 | 1.558% | Não |
| [CVE-2021-32029](https://nvd.nist.gov/vuln/detail/CVE-2021-32029) | postgres | INFO | 6.5 | 1.504% | Não |
| [CVE-2021-3677](https://nvd.nist.gov/vuln/detail/CVE-2021-3677) | postgres | INFO | 6.5 | 1.442% | Não |
| [CVE-2021-23214](https://nvd.nist.gov/vuln/detail/CVE-2021-23214) | postgres | AUTH | 8.1 | 1.901% | Não |
| [CVE-2022-2625](https://nvd.nist.gov/vuln/detail/CVE-2022-2625) | postgres | PRIV | 8.0 | 1.644% | Não |
| [CVE-2022-1552](https://nvd.nist.gov/vuln/detail/CVE-2022-1552) | postgres | PRIV | 8.8 | 3.171% | Não |
| [CVE-2023-2454](https://nvd.nist.gov/vuln/detail/CVE-2023-2454) | postgres | PRIV | 7.2 | 1.519% | Não |
| [CVE-2023-2455](https://nvd.nist.gov/vuln/detail/CVE-2023-2455) | postgres | AUTH | 5.4 | 0.877% | Não |
| [CVE-2023-5868](https://nvd.nist.gov/vuln/detail/CVE-2023-5868) | postgres | INFO | 4.3 | 1.901% | Não |
| [CVE-2023-5869](https://nvd.nist.gov/vuln/detail/CVE-2023-5869) | postgres | RCE | 8.8 | 3.239% | Não |
| [CVE-2023-5870](https://nvd.nist.gov/vuln/detail/CVE-2023-5870) | postgres | DOS | 4.4 | 1.795% | Não |
| [CVE-2022-41862](https://nvd.nist.gov/vuln/detail/CVE-2022-41862) | libpq | INFO | 3.7 | 0.625% | Não |
| [CVE-2021-23222](https://nvd.nist.gov/vuln/detail/CVE-2021-23222) | libpq | INFO | 5.9 | 1.402% | Não |
| [CVE-2021-23017](https://nvd.nist.gov/vuln/detail/CVE-2021-23017) | nginx | RCE | 7.7 | 53.461% | Não |
| [CVE-2022-41741](https://nvd.nist.gov/vuln/detail/CVE-2022-41741) | nginx | RCE | 7.8 | 0.530% | Não |
| [CVE-2022-41742](https://nvd.nist.gov/vuln/detail/CVE-2022-41742) | nginx | INFO | 7.1 | 0.462% | Não |
| [CVE-2023-20198](https://nvd.nist.gov/vuln/detail/CVE-2023-20198) | cisco | PRIV | 10.0 | 70.922% | Sim |
| [CVE-2019-5285](https://nvd.nist.gov/vuln/detail/CVE-2019-5285) | huawei | DOS | 7.5 | 1.656% | Não |
| [CVE-2024-3400](https://nvd.nist.gov/vuln/detail/CVE-2024-3400) | paloalto | INJ | 10.0 | 93.034% | Sim |

Fontes: [NVD](https://nvd.nist.gov/), [FIRST EPSS](https://www.first.org/epss/), [catálogo KEV da CISA](https://www.cisa.gov/known-exploited-vulnerabilities-catalog), [Apache HTTP Server](https://httpd.apache.org/security/vulnerabilities_24.html), [PostgreSQL](https://www.postgresql.org/support/security/13/), [NGINX](https://nginx.org/en/security_advisories.html), [Cisco](https://sec.cloudapps.cisco.com/security/center/content/CiscoSecurityAdvisory/cisco-sa-iosxe-webui-privesc-j22SaA4z), [Palo Alto Networks](https://security.paloaltonetworks.com/CVE-2024-3400) e [Huawei](https://www.huawei.com/en/psirt/security-advisories/2019/huawei-sa-20190522-01-switch-en).
