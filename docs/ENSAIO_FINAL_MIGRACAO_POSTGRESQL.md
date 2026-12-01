# Ensaios finais de migração PostgreSQL — 01/12/2026

Os ensaios abaixo usaram laboratórios locais com dados fictícios ou cópias da
Aurora. Não foram realizados no servidor operacional. As chaves, certificados e
contas de teste são exclusivos dos laboratórios.

## 1. Troca e retorno

Uma cópia independente do SQLite foi carregada em PostgreSQL descartável. Antes
de qualquer escrita após a troca, as duas fontes apresentavam 30 ativos e 153
registros de auditoria. A criação do esquema levou 6,11 s e a carga com
comparação levou 3,20 s, incluindo a inicialização de cada contêiner.

Uma edição fictícia foi então gravada no PostgreSQL. A cadeia permaneceu
íntegra e passou a 154 elos; ao apontar outro processo novamente para a cópia
SQLite, a alteração não estava presente e a cadeia permanecia em 153 elos. A
gravação continuava no PostgreSQL. O exercício demonstra a divergência; não
implementa reconciliação automática nem uma troca real de tráfego do servidor.

## 2. FIRST, TLS e SMTP

* A aplicação consultou a API pública FIRST no laboratório com a conta de banco
  restrita: oito CVEs consultadas, oito atualizadas, sem avisos; a data retornada
  mais recente foi 30/11/2026. O Monte Carlo normal calculou as 32 incidências e
  a auditoria permaneceu íntegra. A transação foi revertida: os dados da cópia
  original não foram atualizados por esse teste.
* Um PostgreSQL de laboratório foi configurado com TLS, `verify-full`, CA
  temporária, nome `postgres` no certificado e regras `hostssl`/`hostnossl`.
  A aplicação conectou com TLS 1.3; CA incorreta, hostname incorreto e conexão
  sem criptografia foram recusados. Isso não homologa certificados, proxy HTTPS
  ou regras de rede do servidor real.
* O MFA por e-mail foi exercitado contra um servidor SMTP TLS falso em loopback,
  usando certificado temporário confiado apenas pelo cliente do teste. O código
  foi validado e sua reutilização negada; a transação foi revertida. Nenhum
  e-mail externo foi enviado e nenhum provedor SMTP real foi homologado.

## 3. Backup, âncora e arquivos

Um backup lógico cifrado e uma âncora foram gerados em diretórios fora do volume
PostgreSQL de laboratório. A cópia do backup foi conferida por SHA-256 e
restaurada em outro banco descartável; a auditoria de 153 registros foi validada
contra a âncora. Os diretórios eram separados, porém estavam na mesma máquina:
isso não comprova cópia externa nem independência física.

Um arquivo fictício também foi cifrado e restaurado manualmente com Fernet,
com hash coincidente. Isso só ensaia a técnica: o backup lógico do Sauron não
inclui automaticamente arquivos externos, configurações ou âncoras, e o teste
manual não implementa um sistema integrado de backup desses arquivos.

## 4. Volume, concorrência e reinício

Uma cópia sintética ampliada para 300 ativos, 302 incidências e 693 registros
de auditoria foi migrada com comparação em 1,94 s. O pico de RSS do processo
Python foi 120.304 KiB, excluindo o PostgreSQL e outros processos. É uma única
amostra local, não uma previsão de tempo ou memória para a base real.

Uma API autenticada com token fictício recebeu 40 consultas HTTP, com até oito
concorrentes: 40 retornaram 200 com total correto de 30 ativos, em 0,68 s;
mediana 59,92 ms e P95 429,74 ms. O token foi revogado ao final. Oito testes
de concorrência passaram contra PostgreSQL com TLS. O PostgreSQL, a aplicação
e o agendador foram reiniciados; os 30 ativos, 32 incidências, TLS 1.3 e a
cadeia de auditoria foram novamente conferidos.

Um teste separado enviou 200 requisições, com até dez simultâneas, à rota
de saúde: 120 retornaram 200 e 80 retornaram 429, sem outras falhas HTTP no
ensaio. A configuração padrão limita a rota a 120 requisições por minuto por
origem e por processo; monitores ou usuários atrás de uma mesma origem podem
compartilhar esse limite. Tempo total: 1,78 s, mediana 87,75 ms, P95 118,33 ms.
Essa rota mede liveness e não exercita a consulta ao PostgreSQL ou os painéis.

## 5. Preparação operacional

O [plano de troca e retorno](PLANO_TROCA_ROLLBACK_POSTGRESQL.md) registra
pré-requisitos, ordem, critérios e decisões pendentes. Ele é um roteiro para
revisão com acesso ao servidor, não autorização nem evidência de implantação.
Chaves e diretórios comuns de certificados também foram excluídos do Git e do
contexto Docker; essas regras não substituem um gerenciador de segredos.
