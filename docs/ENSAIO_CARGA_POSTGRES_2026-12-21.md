# Ensaio local de autenticação com PostgreSQL

Em 21/12/2026, o código `d9ce81a` foi exercitado com o cliente sintético
`scripts/carga_compose/cliente_100.py`. O [registro das medições](resultados/carga-postgres-2026-12-21.json)
contém os resultados e a configuração, sem senhas ou chaves TOTP.

Foi usado um PostgreSQL 16.16 descartável, inicialmente sem tabelas, em rede
Docker interna. A aplicação foi montada somente para leitura na imagem local
`sha256:18fa6b8058a9c7b3fc496bd3482787054fcade0ec6c2569b74a51a15e59b8511`,
com Python 3.12.16, Django 5.2.20 e Gunicorn 23.0.0, dois workers e quatro
threads por worker. O container da aplicação tinha limite de duas CPUs e 1 GiB;
o PostgreSQL não recebeu limite próprio neste ensaio. A aplicação não foi
exposta em portas do computador. Os acessos HTTP foram feitos pelo loopback
do container e a comunicação com o banco usou a rede interna, sem TLS.

Com `DEBUG=0`, a primeira preparação respondeu 503 porque o código montado não
continha os arquivos estáticos coletados. Após `collectstatic` em diretório
temporário e reinício dos workers, o login respondeu 200 e os ensaios abaixo
foram executados. A imagem de produção não foi reconstruída ou homologada nesta
etapa. O banco usou um papel com privilégios para criar e migrar o esquema,
não o papel de aplicação de menor privilégio previsto para uma implantação.

| Concorrência cliente | Resultado de 100 fluxos | Tempo total | P50 | P95 | Máximo |
|---:|---|---:|---:|---:|---:|
| 10 | 4 administradores e 96 operadores com resultados esperados | 49,79 s | 4,91 s | 5,99 s | 7,18 s |
| 100 | 4 administradores e 96 operadores com resultados esperados | 59,96 s | 58,44 s | 59,82 s | 59,89 s |

Cada fluxo obtém CSRF, autentica senha e TOTP, acessa o guia e confere que a
administração aceita administradores e recusa operadores. A medição começa
antes do primeiro GET e inclui a barreira que sincroniza cada grupo, portanto
os percentis são de fluxos completos, não de requisições isoladas. A segunda
execução reutilizou banco e contas da primeira após 35 segundos para evitar
reutilização imediata do TOTP. A cadeia de auditoria foi verificada sem âncora
externa e resultou íntegra.

O P95 próximo de um minuto na rajada merece investigação de experiência e
dimensionamento; não há neste ensaio um limite de aceitação acordado nem
repetições para concluir sua causa. O cliente roda no mesmo container que o
servidor, compartilhando os recursos, e os grupos de 10 e 100 não são uma
comparação controlada de ambientes frios. A execução não testa importações,
simulações, carga mista de escrita, TLS, SMTP, vários IPs, vários hosts ou
operação continuada. Não representa homologação do servidor universitário.

## Investigação das etapas

Em execução separada, um novo banco descartável recebeu 100 contas sintéticas e
o cliente instrumentado realizou uma rajada de 100 fluxos, com os mesmos limites
de CPU, memória, rede e workers descritos acima. O código da aplicação partiu de
`7fdbc72` com a instrumentação local do cliente; os bytes do arquivo montado
do Windows e executado no container tinham SHA-256
`a9ddaed49f3a2febf8301548c373591ca8630a66c19d1adc512dbe2ad1028058`.
A normalização de finais de linha em outro checkout pode alterar esse hash.
Os [agregados completos](resultados/carga-postgres-etapas-2026-12-21.json)
não contêm credenciais nem identificadores de conta.

Os 100 fluxos concluíram com os resultados esperados; P95 do fluxo foi 60,41 s.
Os P95 por etapa foram 21,07 s no envio de senha, 18,40 s no GET do formulário
MFA, 23,04 s no envio do MFA e 20,20 s no acesso ao guia. Esses valores medem
espera e processamento de requisições concorrentes, não o tempo exclusivo de
hash ou consulta. Percentis de etapas distintas não devem ser somados. As
leituras também apresentaram espera elevada; uma única execução não permite
atribuir a causa ao hash, ao banco ou aos workers. A verificação de auditoria
sem âncora externa resultou íntegra. Cliente e servidor continuam compartilhando
o mesmo limite de recursos. Diagnóstico adicional exige ensaios repetidos,
monitoramento de recursos e medição separada das filas e operações do servidor.

## Cliente em container separado e tempos dos workers

Em outra instalação descartável, o código `926cdd2` foi executado em dois
containers: servidor com duas CPUs e 1 GiB; gerador de carga com duas CPUs e
512 MiB. Eles compartilharam apenas o namespace de rede do servidor e um volume
temporário com credenciais sintéticas. O PostgreSQL permaneceu em rede Docker
interna, sem limite próprio de recursos. Foram feitas duas rajadas sucessivas
de 100 fluxos no mesmo banco e contas; aguardou-se mais de 35 segundos entre
elas para não reutilizar imediatamente os códigos TOTP. Os resultados e
agregados estão em [cliente separado](resultados/carga-postgres-cliente-separado-2026-12-21.json).

As duas rajadas obtiveram os 100 resultados esperados. Os P95 dos fluxos foram
59,74 s e 60,49 s, respectivamente. Na segunda, o acesso do Gunicorn registrou
apenas método, caminho sem parâmetros, status e duração, sem credenciais ou
corpos. Para o GET do guia, o P95 foi 21,90 s observado pelo cliente e 0,38 s
no tempo registrado pelo Gunicorn; para o GET de MFA, 19,73 s e 0,61 s. Os P95
dos POSTs de senha e MFA no Gunicorn foram 2,20 s e 2,48 s, respectivamente.
A auditoria foi verificada como íntegra sem âncora externa.

Esses agregados são compatíveis com espera fora do intervalo contabilizado pelo
worker, mas percentis não identificam pares de requisições e não localizam a
fila ou estabelecem causalidade. As execuções não são um experimento controlado:
compartilham máquina, banco e contas entre as duas rajadas; a segunda teve
logging e pode ter caches aquecidos. Mesmo com o gerador separado, ambos os
containers e o banco disputam recursos físicos. Não se deve usar essas amostras
para dimensionar produção ou reduzir controles de autenticação.

## Correlação de requisições individuais

Um novo banco descartável foi criado para outra rajada de 100 fluxos. A
aplicação partiu de `33460b9` e o cliente de teste incluía a instrumentação
de correlação; os bytes montados do Windows tinham SHA-256
`39d76dc7805e3f0c114e879230f0a9ef4cad155cf9efe771eac555ae8006ef37`.
Os containers de cliente e servidor estavam separados, com os mesmos limites
do ensaio anterior e PostgreSQL interno. O servidor registrou somente método,
caminho sem parâmetros, status, duração e ID efêmero de requisição.

Os 100 fluxos terminaram com os resultados esperados, em 71,83 s; o P95 do
fluxo completo foi 71,66 s. As 600 respostas foram pareadas individualmente,
sem IDs ausentes, registros faltantes ou pares inconsistentes. O P95 da
diferença entre o tempo do cliente e o intervalo registrado pelo worker foi
33,43 s para o POST de senha, 27,34 s para o GET de MFA e 21,20 s para o GET
do guia. Os [agregados completos](resultados/carga-postgres-correlacao-2026-12-21.json)
não contêm IDs individuais nem credenciais. A cadeia de auditoria foi verificada
sem âncora externa e resultou íntegra; o log e as contas sintéticas foram
removidos ao fim do ensaio.

A diferença é calculada para cada par antes dos percentis, mas inclui espera
no cliente, transporte e qualquer período fora da medição do Gunicorn. Ela
mostra que uma parcela relevante não aparece no tempo registrado pelo worker
nessa amostra, sem localizar a fila ou provar uma causa. Uma execução isolada
e temporizações com instrumentação não bastam para dimensionar produção.
