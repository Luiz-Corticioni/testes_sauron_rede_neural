# Inventário para migração PostgreSQL — etapa 1

Levantamento em 30/11/2026, na branch `sauron-3d-swd`. Não houve mudança nos
bancos, cópia de dados, leitura de segredos ou acesso ao servidor de produção.
As contagens são fotografias locais e podem mudar com a aplicação em execução.

## Fontes observadas

| Fonte | Estado observado | Limite |
| --- | --- | --- |
| `work/aurora-data/sauron.sqlite3` | SQLite local da prévia Aurora; 30 ativos, 8 vulnerabilidades, 32 incidências, 48 dependências, 8 observações EPSS e 153 registros de auditoria. | Base de demonstração; não há evidência de que seja a base operacional do servidor. |
| `work/demo-data/sauron.sqlite3` | Outra base local; 4 ativos, 5 vulnerabilidades, 6 incidências e 35 registros de auditoria. | É uma base diferente; não deve ser mesclada automaticamente à Aurora. |
| Servidor operacional | Não acessado nesta etapa. | Caminho efetivo, volumes, configurações, contagens e versão instalada ainda precisam ser identificados no host. |

Nas duas bases locais, `PRAGMA quick_check` retornou `ok` e
`PRAGMA foreign_key_check` não retornou violações no momento da leitura. Ambas
tinham 70 migrações Django registradas, com `inventario.0049` como última do
aplicativo. Isso não verifica o conteúdo de negócio, a cadeia de auditoria ou a
consistência das próximas gravações. A base Aurora estava com arquivos WAL e
SHM presentes; não copie somente o arquivo principal enquanto houver escritas.

## Mapa de dados e tratamento proposto

| Grupo | Exemplos de modelos ou tabelas | Tratamento proposto |
| --- | --- | --- |
| Inventário e risco | `Sala`, `Ativo`, `Vulnerabilidade`, `Incidencia`, `Dependencia`, `Software`, `CertificadoDigital`, `Incidente`, `Alerta`, `HistoricoIncidencia`, `SnapshotRisco` | Migrar registros e vínculos; preservar IDs, datas, histórico, valores e restrições. |
| Priorização e análises | `ObservacaoEPSS`, `AvaliacaoSSVC`, `CenarioFinanceiro`, `CenarioFAIR`, `ExecucaoFAIR`, `PerdaFinanceira`, `ServicoNegocio` | Migrar premissas, resultados e relações; conferir campos JSON e valores numéricos. |
| Componentes e relações | `DocumentoInventario`, `ItemSBOM`, `AchadoComponente`, tabela de fontes, `DeclaracaoVEX`, `RelacaoAtivos`, `PerimetroRelacoes`, `MembroPerimetro`, `RevisaoCobertura` | Migrar dados e relações. O conteúdo normalizado dos documentos está no banco, em campo de texto; preservar também seu hash. |
| Observações e remediação | `ObservacaoImportada`, `RevisaoObservacao`, `PoliticaRetencaoObservacoes`, `RelatorioScanner`, `RevisaoAchadoScanner`, `SugestaoCorrecao`, `TicketRemediacao` | Migrar registros, evidências, estados de retenção e referências externas; conferir integrações separadamente. |
| Honeypot e sistema imune | `SensorHoneypot`, `EventoHoneypot`, `RevisaoEventoHoneypot`, `PoliticaRetencaoHoneypot`, `Anticorpo`, `Tolerancia`, `SugestaoImune` | Migrar políticas, dados históricos e vínculos sujeitos à retenção. |
| Identidade e MFA | Usuários, grupos, permissões, tabelas de associação, `DispositivoEmail`, `otp_totp_totpdevice` | Preservar usuários, hashes de senha, permissões e dispositivos mediante teste de autenticação; dados MFA são sensíveis. Tratar códigos temporários conforme política do backup e exigir nova autenticação. |
| Auditoria | `RegistroAuditoria`, âncoras e chave HMAC | Preservar registros, ordem, hashes, chave e âncoras; validar a cadeia e os gatilhos PostgreSQL após a carga. Não recriar a auditoria por sinais durante a importação. |
| Controle interno | `ContadorAtivo`, `VersaoInventario`, `TravaDominio`; sequências PostgreSQL | Preservar ou reconstruir conforme a função e testar criação posterior de ativos. Reajustar sequências e conferir seus valores. |
| Sessões e limites | `django_session`, `LimiteLogin`, `LimiteOrigemAPI` | O backup atual exclui essas tabelas. Planejar encerramento de sessões e tratamento dos limites de segurança durante a janela; não presumir preservação. |
| Credenciais API | `CredencialAPI` | Backup atual exclui essas credenciais. Definir e testar se serão preservadas por uma migração específica ou revogadas e novamente emitidas. |
| Metadados Django | `django_migrations`, `django_content_type`, `auth_permission`, log administrativo | Aplicar migrações no destino; reconciliar tipos, permissões e log sem colisões ou quebra de referências. Não copiar cegamente o histórico de migrações sobre um esquema diferente. |

O exportador lógico de backup também limpa código, nonce e expiração do
dispositivo de e-mail e ignora sessões e os modelos de limites e credenciais
citados. Portanto, backup e migração completa não são automaticamente equivalentes.
Não há decisão tomada nesta etapa de revogar credenciais ou descartar dados.

## Arquivos e configurações fora do banco

* Identificar o `SAURON_DATA_DIR` efetivo, o volume Docker e seus arquivos:
  backups, exportações, cache de fontes, estado das rotinas e eventuais arquivos
  mantidos pelo operador. Avaliar cada categoria antes de copiar ou recriar.
* Preservar e verificar o destino configurado de `SAURON_AUDIT_ANCHOR_PATH`,
  inclusive cópias externas ou syslog, e a chave `SAURON_AUDIT_HMAC_KEY`.
* Preservar e testar a chave `SAURON_BACKUP_KEY` separadamente dos backups;
  inventariar `SAURON_BACKUP_DESTINO_ADICIONAL` e a política de retenção.
* Identificar sem revelar valores `SAURON_SECRET_KEY`, configuração de banco,
  e-mail, NVD, Jira e GLPI, certificados e outros segredos usados no host.
* O cache Django, as travas de rotinas/Monte Carlo e o estado de algumas fontes
  usam arquivos sob `DATA_DIR`. Determinar o que pode ser recriado e manter a
  semântica de compartilhamento entre processos; PostgreSQL não resolve sozinho
  o uso de múltiplos hosts.

## Pendências para concluir o inventário do servidor real

1. Identificar o host autorizado, diretório de implantação, versão/commit em
   execução, projeto Compose, serviços, volumes e caminho real do banco.
2. Inventariar tabelas e contagens por leitura consistente, sem divulgar dados
   individuais ou credenciais; comparar o esquema com a versão do código.
3. Levantar arquivos, cópias de segurança, âncoras, chaves, integrações e
   dependências externas; testar em ambiente isolado, não no banco em produção.
4. Definir com o responsável o tratamento de sessões, tokens API, contadores
   de segurança, cache, retenção, janela de parada e critérios de comparação.
5. Somente então preparar uma cópia verificável e ensaiar backup/restauração;
   a ferramenta de carga para PostgreSQL e sua restauração ainda não existem.
