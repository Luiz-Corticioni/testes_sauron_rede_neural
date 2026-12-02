# Fila de decisões e comparação Trivy

## Fila consultiva

Em **Fila de decisões**, usuários com as permissões de leitura de ativo,
vulnerabilidade e incidência podem pesquisar incidências não corrigidas. A
ordem é calculada pelo banco, com paginação: decisões pendentes, vínculos
sugeridos, prazos internos vencidos, KEV em ativo declarado exposto, demais
KEV, CVSS base a partir de 9 e, por fim, os demais casos. Em cada grupo vêm
primeiro os registros detectados há mais tempo. Ela não altera os registros,
o modelo linear ou o cálculo de Monte Carlo.

A fila apresenta responsável pelo ativo, prazo e EPSS com seu estado de
atualização. EPSS e SSVC **não participam da ordenação**; KEV e exposição são
declarações/observações locais, não prova de comprometimento. A regra é fixa,
não é política configurável por organização ou recomendação automática.
Usuários que também têm as permissões de observações e revisões veem até 20
observações não revisadas ou inconclusivas, respeitando a retenção; elas não
são tratadas como incidências confirmadas.

## Comparação de dois Trivy JSON

Com a importação de observações ativada e as permissões correspondentes, acesse
**Importar observações → Comparar dois relatórios Trivy**. Envie o relatório
anterior e o atual, cada um com até 2 MiB, e declare a comparabilidade da origem
e do escopo. Exige Trivy SchemaVersion 2, ao menos um grupo e as mesmas combinações
de alvo, classe e tipo, com lista `Vulnerabilities` explícita em cada grupo.
Alvo repetido em grupos é recusado para evitar associações ambíguas.

São apresentados novos, persistentes e ausentes, com deduplicação de achados
idênticos e contagem de CVEs ignoradas. A identidade usa alvo, CVE e pacote;
uma versão alterada no mesmo pacote aparece no achado persistente. O resultado
fica somente na resposta e não grava arquivos, muda incidências, cria chamados
ou declara a correção. Ausência de achado no novo arquivo não comprova que a
vulnerabilidade foi corrigida nem que o scanner cobriu o mesmo perímetro.
Relatórios truncados, vazios, sem lista explícita, conflitantes ou de alvos
distintos são recusados. Para registrar uma sugestão revisável de correção para
uma incidência, use o fluxo existente **Comparar scan** na incidência.

## Implantação e limites

Os ensaios de PostgreSQL e recuperação estão em
[paridade](PARIDADE_POSTGRESQL_2026-12-02.md). A troca do servidor real ainda
depende de acesso, backup, ensaio e homologação. O acesso HTTP direto solicitado
e seus limites estão em [acesso de rede](ACESSO_REDE_PRIVADA.md).
Trivy, Jira/GLPI e dados externos ainda requerem validação com fontes reais e
credenciais autorizadas para cada ambiente. Esta entrega não acrescenta SBOM,
novos coletores Nmap/GLPI, novos relatórios financeiros ou interface de política
configurável; são trabalhos posteriores.
