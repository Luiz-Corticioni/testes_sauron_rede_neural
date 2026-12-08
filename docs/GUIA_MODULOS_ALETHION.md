# Áreas do Alethion

Alethion é o nome adotado para a evolução do projeto anteriormente apresentado
como Sauron. A marca do cabeçalho e o catálogo usam o selo claro escolhido; a
transição de nomes ainda é gradual. Identificadores técnicos, URLs, variáveis
`SAURON_*`, arquivos, banco de dados, alguns títulos e relatórios históricos
continuam com o nome anterior para preservar compatibilidade.

O selo também acompanha o índice global no panorama e na simulação de
prioridades. O número e o texto informam o resultado e a ausência de dados;
a cor do selo é apenas um apoio visual. O índice não é probabilidade de ataque.

O catálogo **Áreas do Alethion** fica no início da navegação e mostra somente
os acessos permitidos à conta. Cada nome abre uma página própria de navegação;
áreas sem nenhum acesso permitido não são exibidas e sua página retorna 404.
Cada rota continua verificando suas próprias
permissões. Os nomes são áreas funcionais da mesma aplicação Django: não são
produtos separados, serviços independentes ou bancos isolados.

| Área | Função | Como começar | Limite importante |
|---|---|---|---|
| **Skopos** | Panorama | Abra **Visão geral**. | O cálculo depende do inventário e dos vínculos cadastrados. |
| **Atlas** | Inventário e serviços | Consulte **Ativos**, **Software** ou **Serviços de negócio**. | Um serviço e seu perímetro são declarações, não prova de impacto. |
| **Lumen** | Fontes e evidências | Consulte **Estado das fontes**, **CVE e KEV**, documentos ou comparação de scanner. | Ausência de informação não comprova segurança; importações exigem revisão. |
| **Krisis** | Prioridades e decisões | Abra a **Fila de decisões** ou as **Incidências**. | A ordem é consultiva e tem regras explícitas; SSVC histórico não muda a ordem. |
| **Mneme** | Investigações | Abra **Escolher incidência** e use **Investigações** na linha desejada. | A trilha registra análises humanas; referências textuais não verificam anexos. |
| **Nexus** | Grafos e relações | Explore **Grafo de relações**, relações por camada e cobertura. | Um caminho declarado não comprova ataque ou indisponibilidade. |
| **Tyche** | Cenários financeiros | Abra **Monte Carlo**, **Cenários FAIR** ou **Cenários financeiros**. | Resultados são simulações condicionadas às premissas, não previsões garantidas. |
| **Praxis** | Tratamento | Abra **Incidências** ou **Alertas e decisões**. | Estados e ações dependem de autorização e decisões humanas. |
| **Logos** | Relatórios | Abra **Visão executiva**, quando sua conta tiver as permissões necessárias. | O resumo depende dos registros existentes e de sua qualidade. |
| **Lab** | Laboratórios | Explore **Modo Euler**, **Sistema imune** e **Sensores de isca**. | São recursos exploratórios; eventos importados não comprovam comprometimento. |
| **Core** | Operação e administração | Consulte o **Guia rápido**, **Auditoria** ou a documentação da API. | Auditoria e API continuam sujeitas às permissões próprias. |

Para percorrer uma evidência até uma decisão, comece no Lumen com um arquivo
de scanner, revise o achado e sua procedência, siga para a incidência e a fila
no Krisis e registre a investigação no Mneme. A decisão de triagem não altera
automaticamente o estado da incidência. Consulte [o fluxo detalhado](FLUXO_EVIDENCIA_DECISAO.md).

Os nomes são uma organização de interface inspirada nas sugestões discutidas
para o projeto. Sua adoção aqui não comprova disponibilidade como marca. Para
o mapeamento técnico e as dependências reais, consulte
[arquitetura do hub](ARQUITETURA_HUB_MODULOS.md). Para implantação e recuperação,
consulte [PostgreSQL](MIGRACAO_POSTGRESQL.md), [ensaio de restauração](ENSAIO_RESTAURACAO_POSTGRESQL.md)
e [plano de troca e retorno](PLANO_TROCA_ROLLBACK_POSTGRESQL.md).
