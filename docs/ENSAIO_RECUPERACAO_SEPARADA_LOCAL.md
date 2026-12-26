# Ensaio local de recuperação em instâncias separadas

O ensaio foi executado no Windows com o código `8da631e`, Python do ambiente
local e dois contêineres PostgreSQL 16 descartáveis e distintos. As senhas,
chaves, configuração, registros e arquivo eram fictícios. As conexões dos testes
usaram `127.0.0.1` com portas dinâmicas e `sslmode=disable`; não foi testado TLS.

## Sequência e resultados

1. Na origem, aplicaram-se as migrações e foram criados um usuário de ensaio,
   grupo com permissão de leitura de ativos, dispositivo TOTP confirmado e um
   ativo. Uma âncora foi criada e a cadeia verificada.
2. Gerou-se um backup lógico cifrado versionado. O backup, a âncora, um arquivo
   fictício e um arquivo de configuração de teste contendo as chaves fictícias
   foram copiados para outra pasta. Não foram testadas permissões de acesso do
   sistema de arquivos nem segregação de funções nessa cópia.
3. O contêiner e os arquivos da origem de ensaio foram removidos. Um segundo
   contêiner PostgreSQL, com banco `sauron_migracao_ensaio`, recebeu migrações e
   o backup por `ensaiar_restauracao_postgres --destino-descartavel`. A âncora e
   o arquivo foram copiados manualmente; as variáveis de configuração fictícias
   foram lidas da cópia e passadas ao processo. Isso não testou diretamente a
   leitura automática de um `.env` operacional.
4. No destino, passaram a verificação de cadeia com a âncora restaurada, a
   conferência dos bytes do arquivo e da âncora, a consulta ao ativo, a
   verificação da senha fictícia, da permissão do grupo e da presença do TOTP.
   Não foi feito login completo no navegador nesse ensaio. Os contêineres e os
   diretórios temporários específicos foram removidos após o teste.

Os comandos de backup, restauração e auditoria e seus pré-requisitos estão em
[banco e recuperação](BANCO_BACKUP_RECUPERACAO.md) e
[ensaio PostgreSQL](ENSAIO_RESTAURACAO_POSTGRESQL.md). O teste não preservou um
artefato recuperável: os materiais eram exclusivamente fictícios e temporários.

## Limites e próximo ensaio

As duas instâncias e a pasta de cópia estavam no **mesmo host**. Remover a origem
fictícia testa separação lógica, mas não falha do host, redundância física,
durabilidade das cópias ou independência das chaves. Não foram avaliados
volumes reais de aplicação, `.env` operacional, permissões de arquivos, acesso
externo, SMTP, jobs, rede institucional ou tempo de recuperação de produção.

Para completar a recuperação verificável, use ambiente e armazenamento
separados autorizados, defina uma lista de arquivos e chaves aplicável à
instalação e teste leitura por pessoas e contas apropriadas. Valide o conjunto
restaurado, a âncora externa, login e MFA, integrações e retorno; registre o que
foi coberto e preserve as fontes. A homologação universitária permanece adiada.
