# Revisão de segurança — Alethion

Data: 22/12/2026. Escopo: revisão dirigida do código Django, consultas SQL,
autenticação, limites de aplicação e configuração Docker; testes locais em
SQLite e PostgreSQL descartáveis. O servidor universitário, a rede e a
configuração efetiva de proxy/firewall não foram acessados. Não foi realizado
teste de intrusão completo, teste de DDoS nem auditoria completa de todas as
dependências. Ausência de achado não garante ausência de vulnerabilidade.

## Resumo

Foi reproduzido e corrigido o crescimento evitável da tabela de limites de
login após bloqueio de uma origem. Os pontos de SQL examinados usam ORM,
parâmetros ou identificadores de tabelas controlados pela aplicação; uma busca
de ativos foi testada com sintaxe de injeção. Há risco residual relevante de
negação de serviço, inclusive por gravações de auditoria e pelo custo da
autenticação, e a proteção contra DDoS depende também de infraestrutura que
não está validada aqui.

## Riscos altos a tratar na implantação

### SEG-01 — Disponibilidade não demonstrada sob rajadas ou DDoS

**Evidência:** o perfil PostgreSQL limita a aplicação a uma CPU e 512 MiB
([compose.postgres.yaml:60](compose.postgres.yaml#L60)); testes sintéticos
anteriores registraram atrasos elevados e falhas de MFA em uma rajada de 100
acessos ([ensaio](docs/ENSAIO_CARGA_VARIAVEL_2026-12-22.md)). O endpoint de
saúde limita por IP com cache local por processo, não global
([saude.py:9](inventario/web/saude.py#L9)).

**Impacto:** usuários legítimos podem sofrer atrasos ou indisponibilidade; o
controle de login não filtra ataques volumétricos de rede nem garante capacidade
de atendimento distribuído.

**Ação:** validar na implantação limites de conexões, ritmo e tamanho de
requisição em proxy/firewall confiável, timeouts, monitoramento e restrição de
origens; dimensionar recursos usando cargas representativas e repetidas. Para
exposição pública, combinar com proteção de rede do provedor. A presença e a
configuração desses controles no servidor não foram verificadas. Referência:
[OWASP — Denial of Service](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html).

### SEG-02 — Fluxos bloqueados ainda geram escrita de auditoria

**Evidência:** logins bloqueados e respostas 403 registram eventos
([seguranca.py:49](inventario/seguranca.py#L49),
[seguranca.py:109](inventario/seguranca.py#L109)); escritas da cadeia usam
trava transacional compartilhada
([auditoria.py:31](inventario/infraestrutura/auditoria.py#L31)).

**Impacto:** muitas requisições negadas podem consumir espaço e disputar a
trava com operações legítimas. Não foi medido um limiar de exploração nem
demonstrada indisponibilidade por esse caminho nesta revisão.

**Ação:** limitar tráfego antes da aplicação e monitorar armazenamento, latência
e volume de eventos. Estudar agregação ou enfileiramento com preservação da
integridade e rastreabilidade; não remover auditoria sem desenho e testes.

## Riscos médios

### SEG-03 — HTTP explícito em rede privada expõe credenciais e sessão em trânsito

**Evidência:** a configuração permite HTTP direto se
`SAURON_HTTP_REDE_PRIVADA=1` e hosts forem privados
([settings.py:262](sauron_web/settings.py#L262)).

**Impacto:** em rede acessível a terceiros, o tráfego pode ser observado ou
alterado; a existência de MFA não protege o cookie de sessão em trânsito.
Não se conhece a configuração efetiva do servidor.

**Ação:** usar HTTPS com certificado confiável, cookies seguros e proxy
configurado corretamente; validar a política de rede antes da implantação.
Não habilitar redirecionamento ou cookies seguros em uma instalação HTTP sem
antes disponibilizar TLS, pois isso impediria o acesso.

## Achado corrigido

### SEG-04 — Crescimento da tabela de limites após bloqueio

**Severidade:** média. **Evidência:** antes da correção, após atingir o limite
de nomes por IP, 30 novos nomes bloqueados criavam 60 registros adicionais.
Agora a origem é verificada antes de criar registros de par e usuário
([limites_login.py:23](inventario/infraestrutura/limites_login.py#L23)).

**Validação:** teste de regressão; 43 testes passaram em SQLite e 52 em
PostgreSQL, incluindo MFA e concorrência. A correção não elimina o risco
residual de auditoria descrito em SEG-02.

## SQL injection e demais controles verificados

* A busca da API usa filtros do ORM e uma lista permitida de ordenações
  ([api_v1.py:104](inventario/web/api_v1.py#L104)); o teste acrescentado
  verifica busca com sintaxe SQL, rejeição de ordenação indevida e preservação
  dos dados. Passou em SQLite e PostgreSQL. Esta é uma amostra, não cobertura
  exaustiva de todas as entradas e bancos.
* A consulta SQL de sprint usa parâmetros vinculados
  ([consultas_sprint.py:18](inventario/infraestrutura/consultas_sprint.py#L18)).
  Consultas administrativas de restauração merecem revisão contínua porque
  constroem SQL com nomes de tabelas internos; elas não foram submetidas a um
  teste de intrusão exaustivo nesta etapa.
* CSRF, autenticação, MFA, CSP e validação de proxy estão configurados no
  projeto. As simulações usam limite de concorrência por diretório de dados;
  ele não é um controle distribuído entre máquinas com armazenamento separado.
* `Django==5.2.20` está fixado no projeto. As
  [notas oficiais da versão](https://docs.djangoproject.com/en/5.2/releases/5.2.20/)
  descrevem correções de segurança; isso não é uma auditoria de todas as
  dependências nem garante que a imagem instalada no servidor use essa versão.

## Próximos passos

1. Executar análise atualizada de dependências e da imagem construída, com
   tratamento dos resultados e atualização acompanhada de testes.
2. Projetar e testar proteção de borda e política de auditoria sob excesso de
   requisições, incluindo limites de disco e alertas, sem degradar a trilha.
3. Repetir ensaios autorizados em ambiente isolado, com tráfego misto e limites
   reais, sem gerar DDoS contra redes de terceiros.
4. Na futura homologação, verificar TLS, proxy, firewall, portas, contas,
   restauração e observabilidade na configuração efetivamente implantada.
