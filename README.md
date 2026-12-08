<div align="center">
  <img src="docs/assets/alethion-capa.svg" alt="Alethion: observatório de exposição cibernética. Um selo de poço cercado por linhas que representam conexões." width="100%">

# Alethion

  **Observe o contexto. Investigue as evidências. Decida com clareza.**

  [Conheça as áreas](#um-hub-várias-perspectivas) · [Experimente](#abrir-a-interface-gráfica) · [Documentação](docs/README.md) · [Roadmap e limites](docs/ROADMAP_ATUAL.md)
</div>

---

## Uma visão compartilhada do risco

O Alethion, anteriormente apresentado como Sauron, reúne inventário, vulnerabilidades,
fontes de dados e cenários para ajudar equipes técnicas e responsáveis pelo negócio
a compreender a exposição cibernética. É um protótipo de apoio à decisão, com
interface web e de terminal: seus resultados dependem dos dados cadastrados e da
revisão humana.

```mermaid
flowchart LR
    A["1 · Conhecer<br/>Ativos e serviços"] --> B["2 · Investigar<br/>Fontes e evidências"]
    B --> C["3 · Contextualizar<br/>Relações e prioridades"]
    C --> D["4 · Decidir<br/>Tratamento e registro"]
    C -. "premissas" .-> E["Explorar cenários<br/>Impacto financeiro"]
    D --> F["Comunicar<br/>Visões e relatórios"]
```

Uma incidência conecta uma vulnerabilidade a um ativo. A partir dela, a equipe pode
revisar evidências, investigar o contexto, registrar decisões e acompanhar o
tratamento. As simulações financeiras ajudam a discutir hipóteses; não preveem
perdas reais nem comprovam que um ataque ocorrerá.
[Veja o fluxo de evidência até decisão](docs/FLUXO_EVIDENCIA_DECISAO.md).

## Um hub, várias perspectivas

| Área | Para explorar | Comece por |
|:---|:---|:---|
| **Skopos** | Panorama da exposição | Visão geral |
| **Atlas** | Ativos, software e serviços de negócio | Ativos ou Serviços de negócio |
| **Lumen** | Fontes, evidências e importações | Estado das fontes ou comparação de scanner |
| **Krisis** | Incidências, prioridades e decisões | Fila de decisões |
| **Mneme** | Investigações e hipóteses | Investigações de uma incidência |
| **Nexus** | Dependências, grafos e cobertura | Grafo de relações |
| **Tyche** | Cenários de risco e impacto financeiro | Monte Carlo |
| **Praxis** | Acompanhamento de tratamentos | Incidências ou Alertas e decisões |
| **Logos** | Comunicação dos resultados | Visão executiva |
| **Lab** | Modelos e experiências exploratórias | Modo Euler, Sistema imune ou Sensores de isca |
| **Core** | Operação, auditoria e integrações | Guia rápido ou documentação da API |

O catálogo mostra apenas os acessos permitidos à conta. As áreas organizam uma
mesma aplicação Django; não são serviços independentes. A mudança de marca é
gradual, portanto arquivos, variáveis e documentos históricos ainda podem usar
**Sauron**. [Conheça as áreas e seus limites](docs/GUIA_MODULOS_ALETHION.md) e a
[arquitetura do hub](docs/ARQUITETURA_HUB_MODULOS.md).

## Antes de interpretar os resultados

- O Alethion não substitui EDR, SIEM, scanners ou uma equipe de resposta.
- Um vínculo ou caminho no grafo não comprova ataque, exploração ou impacto real.
- Cenários financeiros são simulações condicionadas às premissas informadas.
- Resultados e referências de controles não são certificações de segurança ou conformidade.
- Euler, contágio, sistema imune e iscas são recursos exploratórios; precisam de avaliação antes de uso operacional.

O [roadmap atual](docs/ROADMAP_ATUAL.md) distingue implementações, testes e
pendências. Para atualizar uma instalação existente, preserve e teste uma cópia
do banco, arquivos e chaves: o Compose PostgreSQL cria um banco separado e **não
migra automaticamente os dados do SQLite**. Consulte a [referência de banco e recuperação](docs/BANCO_BACKUP_RECUPERACAO.md)
e o [plano de troca e retorno](docs/PLANO_TROCA_ROLLBACK_POSTGRESQL.md).

## Comece por aqui

| Quero... | Acesse |
|:---|:---|
| Instalar no Windows ou Linux | [Windows](docs/INSTALACAO_WINDOWS.md) · [Linux](docs/INSTALACAO_LINUX.md) |
| Subir com Docker ou planejar implantação | [Docker](docs/DOCKER_TRABALHO_2.md) · [Implantação](docs/IMPLANTACAO.md) |
| Preparar administrador e segundo fator | [Primeiro administrador e login](#primeiro-administrador-e-login) · [E-mail e MFA](docs/EMAIL_E_MFA.md) |
| Aprender a usar cada funcionalidade | [Manual de uso](docs/GUIA_DE_USO.md) · [Guia simples](docs/GUIA_SIMPLES_REANALISE_2026-11-10.md) |
| Entender dados, arquitetura e limitações | [Qualidade dos dados](docs/QUALIDADE_DADOS.md) · [Arquitetura](docs/ARQUITETURA.md) · [Roadmap](docs/ROADMAP_ATUAL.md) |
| Integrar ou conhecer a documentação técnica | [Credenciais de integração](docs/CREDENCIAIS_INTEGRACAO.md) · [Índice completo](docs/README.md) |

O código próprio é disponibilizado sob a [Apache License 2.0](LICENSE).
Componentes de terceiros mantêm suas respectivas licenças e avisos; consulte a
[decisão de licença](docs/DECISAO_LICENCA.md).

## Abrir a interface gráfica

Escolha **uma** forma de execução. Uma instalação local e uma instalação em Docker
podem ter bancos e usuários diferentes; criar uma conta em uma não a cria na outra.

### Windows, sem Docker

1. Tenha o projeto em uma pasta e instale Python 3.12. Abra um PowerShell nessa
   pasta, onde está o arquivo `manage.py`.
2. Siga a [instalação inicial no Windows](docs/INSTALACAO_WINDOWS.md), que prepara
   as dependências, o banco e o primeiro administrador. Faça essa preparação antes
   de tentar entrar pela primeira vez.
3. Inicie a interface:

   ```powershell
   & ".\.venv\Scripts\python.exe" scripts\iniciar_web.py
   ```

4. Mantenha o terminal aberto e acesse [http://127.0.0.1:8000/entrar/](http://127.0.0.1:8000/entrar/).
   Para encerrar, volte ao terminal e pressione `Ctrl+C`.

Após a preparação, `iniciar_sauron_web.bat` também inicia a interface. Para executar
as rotinas periódicas, mantenha o agendador em outro terminal, conforme o guia Windows.
Esse endereço HTTP é para o próprio computador, não para publicação na internet.

### Docker local

Com Docker Desktop e Compose funcionando, prepare o `.env` privado e execute
`docker compose up -d --build` na pasta do projeto. O roteiro completo, incluindo
comandos de cadastro e verificação, está em [Docker](docs/DOCKER_TRABALHO_2.md).
O Compose padrão publica o site localmente em
[http://127.0.0.1:2228/entrar/](http://127.0.0.1:2228/entrar/). A porta **8000**
continua sendo usada dentro do container; o navegador usa **2228** no computador.

Para Linux, consulte [instalação Linux](docs/INSTALACAO_LINUX.md). Para acesso
por outra máquina, domínio e HTTPS exigem configuração de servidor e rede: siga
[implantação](docs/IMPLANTACAO.md) e a seção de HTTPS do guia Docker.

## Primeiro administrador e login

O primeiro administrador do Sauron é criado **uma vez por banco novo**. Não há
usuário ou senha padrão obrigatórios. Na instalação Windows já preparada, execute:

```powershell
& ".\.venv\Scripts\python.exe" manage.py cadastrar_administrador --usuario admin --email seu_email@gmail.com
```

Troque o endereço pelo seu; o e-mail é opcional ao criar a conta. O comando solicita
uma senha escolhida por você e sua confirmação. `admin` é apenas um exemplo de
nome. O cadastro inicial não exige sessão administrativa, MFA ou SMTP previamente
configurados, mas **não inicia a sessão**. Se já existir um superusuário, o comando
recusa criar outro; use a conta existente e a administração autenticada.

No Docker, após `docker compose up -d --build`, o equivalente é:

```powershell
docker compose exec -it sauron python manage.py cadastrar_administrador --usuario admin --email seu_email@gmail.com
```

Depois configure pelo menos um segundo fator e entre na página de login:

1. Informe o usuário e a senha escolhidos.
2. Na página **Verificação em duas etapas**, use um dos métodos abaixo. Ela pede
   novamente a senha atual junto com o código.
3. Após entrar, abra **Guia rápido** no menu para consultar orientações dentro do site.

**Aplicativo autenticador (TOTP):** para a conta `admin` do exemplo, provisione o
dispositivo no terminal da instalação e cadastre a chave Base32 exibida em um aplicativo
autenticador compatível. A URI é um segredo; não a publique nem compartilhe.

```powershell
# Windows sem Docker
& ".\.venv\Scripts\python.exe" manage.py provisionar_mfa --usuario admin

# Docker: use este comando em vez do anterior
docker compose exec -it sauron python manage.py provisionar_mfa --usuario admin
```

Na tela de MFA, abra **Usar aplicativo autenticador**, informe a senha e o código
atual e clique em **Verificar autenticador**. Para cadastrar a chave no celular,
consulte o [passo a passo do TOTP](docs/EMAIL_E_MFA.md#aplicativo-autenticador-passo-a-passo).

**Código por e-mail:** configure primeiro uma conta de envio SMTP autorizada no
servidor, seguindo [e-mail e MFA](docs/EMAIL_E_MFA.md). Na tela, clique em **Enviar
código por e-mail** e informe senha e código recebido. O código vale cinco minutos
e pode ser usado uma vez. Um endereço Gmail ou UFU cadastrado como destinatário não
configura, sozinho, o serviço que envia as mensagens.

O administrador **do servidor ou do Windows** é uma conta externa ao Sauron. O
cadastro inicial não pede a senha dela, mas quem executa o comando precisa ter
acesso autorizado ao terminal e ao banco ou container da instalação. Para troca de
e-mail, recuperação de TOTP e diagnóstico de envio, consulte [e-mail e MFA](docs/EMAIL_E_MFA.md).

## Usar o inventário

Para uma demonstração isolada, use um banco vazio e escolha **Carregar empresa Aurora** no painel,
ou execute `python manage.py seed_demo --empresa-realista`. O cenário cria 30 ativos simulados,
oito CVEs reais e relações hipotéticas; não altera inventários preenchidos. A fotografia EPSS da
FIRST tem data de 27/11/2026 e fica desatualizada após dois dias. Na página de simulação financeira,
use **Consultar FIRST e atualizar EPSS** para obter dados recentes; isso depende de rede e permissões.
Produtos e CVEs são reais, mas configuração, ocorrências e impactos são hipóteses, não detecções.

Há ainda duas versões alternativas da Aurora, **conturbada** e **controlada**,
com 50 ativos fictícios e 32 CVEs reais em cada cenário. Para preparar uma delas
em um inventário vazio, escolha apenas um comando:

```bash
python manage.py seed_demo --cenario-aurora conturbado
python manage.py seed_demo --cenario-aurora controlado
```

As fotografias EPSS e KEV são datadas; ocorrências e relações são hipotéticas. O
comando não carrega o cenário quando detecta dados nos modelos principais do
inventário. Para preservar seus dados e comparar cenários, use bancos de teste
separados. Consulte o [manual de uso](docs/GUIA_DE_USO.md).

Um percurso para conhecer o sistema com dados fictícios:

1. Em **Salas e subsetores** e **Ativos**, registre uma localização e um equipamento,
   indicando responsável e criticidade. A disponibilidade de telas depende das permissões.
2. Em **Vulnerabilidades**, registre ou consulte uma falha. Vincule-a ao ativo para
   criar uma **incidência**, isto é, o registro de que aquela falha afeta aquele ativo.
3. Em **Dependências**, registre se outro ativo depende do primeiro e confira a
   direção e o peso informados.
4. Consulte **Mapa de dependências**, **Matrizes** e **Prioridade de correção** para
   entender o modelo e comparar tratamentos. Simulações não aplicam correções reais.
5. Registre tratamento e evidências em **Incidências** e acompanhe **Alertas e decisões**.

Para instruções de CVE/KEV, EPSS, SSVC, software e documentos, relações por camada,
cobertura, perda financeira, Modo Euler, importação, exportação e administração,
use o [manual de uso](docs/GUIA_DE_USO.md). Para cada recurso ele indica onde começar,
o que informar, o que conferir e suas limitações.

## Documentação e situação do projeto

Os guias e relatórios ficam em [`docs/`](docs/README.md). O índice separa caminhos
para usuários, administradores, avaliadores e desenvolvedores. Relatórios de fases e
auditorias são históricos: datas, contagens de testes e funcionalidades futuras
descritas neles refletem a época de cada documento.

O Sauron não é um EDR nem detecta ou bloqueia malware por conta própria. Fontes
externas e e-mail dependem de rede e configuração. O backup do Sauron protege seus
dados, não os arquivos de toda a organização; mantenha cópias independentes e teste
a restauração. Veja [validação](docs/VALIDACAO.md), [reanálise e limites](docs/RELATORIO_REANALISE_2026-11-10.md)
e [requisitos do trabalho](docs/RELATORIO_TRABALHO_2.md). A execução no servidor por
24 horas e o envio real de MFA precisam ser comprovados no ambiente de destino.
