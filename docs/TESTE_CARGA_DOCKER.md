# Ensaio local de 100 clientes no Compose

[Documentação](README.md) · [Resultados observados](RELATORIO_DOCKER_CURADORIA_2026-11-15.md)

O procedimento cria 100 contas **sintéticas** num banco descartável próprio: quatro superusuários e 96 integrantes de Operadores. O cliente sincroniza as requisições de senha por grupos segundo a concorrência escolhida. Cada fluxo conclui TOTP, acessa o guia, consulta a API protegida de ativos e verifica acesso à administração (200 para os quatro administradores; 403 para os operadores). O guia exige login e MFA pelo middleware global, embora a view não tenha decorador próprio. A consulta à API acrescenta uma verificação explícita da permissão de leitura de ativos. O alvo do cliente é fixo em `127.0.0.1:2230`. As contagens e tempos não contêm senhas; p50/p95 incluem espera na barreira e duração do fluxo completo, não apenas o tempo individual do hash.

Em uma verificação funcional local do cliente atualizado com PostgreSQL 16,
10 contas sintéticas (concorrência 5) concluíram o fluxo, incluindo quatro
administradores e seis operadores. Aplicação e cliente compartilharam o mesmo
contêiner, sem limites de recursos equivalentes aos do Compose; esse resultado
confirma o fluxo exercitado, não a capacidade ou a configuração de produção.
Os ensaios anteriores não consultavam a API protegida e seus tempos não são
diretamente comparáveis aos do cliente atualizado.

Também é possível exercitar as primeiras 10 ou 20 contas sintéticas ordenadas
com `--usuarios 10 --concorrencia 5`, por exemplo. A fixture continua exigindo
as 100 contas únicas `bench-000` a `bench-099`; as quatro primeiras são
administradoras. São aceitos 1, 5, 10, 20 ou 100 clientes simultâneos, desde
que formem grupos completos para a quantidade escolhida. O padrão permanece
100 usuários simultâneos. O P95 usa a quantidade real de amostras; com apenas
10 fluxos ele é o máximo observado e não é uma estimativa estável.

`janelas_mfa` agrega, por resposta HTTP 302 ou outra resposta ao POST de MFA,
quantos períodos TOTP transcorreram entre a geração e o recebimento da resposta
pelo cliente: zero, um, dois ou mais, ou indeterminado. Uma geração na fronteira
de período é marcada como indeterminada. O indicador não registra códigos,
chaves, contas ou horários individuais; tampouco identifica o instante em que o
servidor verificou o código. Uma resposta 302, isoladamente, não comprova que
todo o fluxo concluiu: o acesso ao guia e a autorização continuam sendo testados.

O campo `etapas_s` apresenta quantidade de amostras e p50, p95 e máximo por
etapa atingida: GET/CSRF de login, barreira, envio de senha, GET/CSRF de MFA,
envio de MFA, guia e administração. A amostra inclui etapas executadas em fluxos
que depois falharam, e etapas não atingidas não entram em seu denominador. Os
tempos incluem espera no cliente, filas e processamento no servidor; não medem
isoladamente o hash ou o banco. O resultado contém apenas agregados e códigos de
estado, sem nomes de conta, senhas, TOTP ou corpos de resposta.

Para um diagnóstico sintético com cliente e Gunicorn separados, é possível
passar `--log-gunicorn /caminho/para/tempos.log`. O log deve estar acessível em
leitura ao cliente e usar exclusivamente o formato Gunicorn
`%(m)s %(U)s %(s)s %(D)s %({x-request-id}o)s`: método, caminho sem parâmetros,
status, duração em microssegundos e o `X-Request-ID` da resposta. Não use logs
de produção ou formatos com corpos, usuários, credenciais ou parâmetros.
O arquivo é limitado a 2 MiB. O cliente cruza os identificadores em memória e
publica apenas contagens e percentis por rota/status, inclusive requisições sem
ID, sem log ou inconsistentes. IDs repetidos, rotas/status divergentes e tempos
impossíveis não entram nas amostras pareadas. O tempo fora do intervalo do
worker inclui cliente, transporte e esperas; não identifica uma fila específica.
O log temporário ainda permite correlacionar requisições e deve ser protegido e
removido junto com as credenciais sintéticas após o ensaio.

Use somente numa máquina e projeto descartáveis. A fixture se recusa a operar sem `SAURON_CARGA_DESCARTAVEL=1` ou em banco que já tenha usuários ou ativos; isso é defesa adicional, não substitui a verificação do projeto Compose. O teste executa hashes Argon2 reais e pode consumir recursos. A senha e chaves TOTP são fictícias e ficam temporariamente em `credentials.json`; proteja e remova esse arquivo. O resultado não testa SMTP, comportamento multi-host, dados reais, acesso por outros endereços IP nem operação continuada.

## Exemplo no PowerShell, a partir da raiz do repositório

Pré-requisitos: Docker Desktop Linux ativo, Python e dependências do projeto instalados no ambiente atual, `.env` privado de teste com `SAURON_SEED=0`, porta 2230 disponível. Verifique se não existe um projeto Compose chamado `sauroncarga` antes de iniciar; nomes de projeto iguais compartilham recursos. O exemplo usa um diretório novo no TEMP, sem copiar dados reais.

```powershell
$repositorio = (Get-Location).Path
$env:SAURON_CARGA_DIR = Join-Path $env:TEMP ('sauron-carga-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $env:SAURON_CARGA_DIR | Out-Null
Copy-Item -LiteralPath scripts/carga_compose/preparar.py -Destination $env:SAURON_CARGA_DIR

docker compose -p sauroncarga -f compose.yaml -f scripts/carga_compose/compose.carga.yaml up -d --build
# Prossiga somente se a inicialização terminar sem erro.
docker compose -p sauroncarga -f compose.yaml -f scripts/carga_compose/compose.carga.yaml exec -T -e SAURON_CARGA_DESCARTAVEL=1 sauron python manage.py shell -c "exec(open('/bench/preparar.py', encoding='utf-8-sig').read())"
# Prossiga somente se a fixture confirmar o banco descartável.
Push-Location $env:SAURON_CARGA_DIR
python (Join-Path $repositorio 'scripts/carga_compose/cliente_100.py')
# Em outro projeto e banco descartável, compare também grupos de 10 ou 20:
# python (Join-Path $repositorio 'scripts/carga_compose/cliente_100.py') --concorrencia 10
# Opcional: bloqueia uma conta sintética por até 15 minutos.
python (Join-Path $repositorio 'scripts/carga_compose/tentativas_invalidas.py')
Pop-Location

docker inspect --format 'status={{.State.Status}} oom={{.State.OOMKilled}} reinicios={{.RestartCount}}' sauroncarga-sauron-1
docker exec sauroncarga-sauron-1 cat /sys/fs/cgroup/memory.peak
# Confira o HTTP 200 e o JSON de saúde após o teste.
Invoke-WebRequest http://127.0.0.1:2230/api/saude/
Remove-Item -LiteralPath (Join-Path $env:SAURON_CARGA_DIR 'credentials.json')
docker compose -p sauroncarga -f compose.yaml -f scripts/carga_compose/compose.carga.yaml down
```

O volume sintético continua existindo após `down`; não remova volumes de outros projetos. `memory.peak` é cumulativo desde a criação do container e inclui preparação. O cliente sai com código diferente de zero se os resultados de quatro administradores e 96 operadores não forem os esperados. O ensaio opcional de senha inválida espera cinco respostas de falha e uma resposta 429; ele bloqueia a conta sintética e deve rodar depois dos logins válidos. A versão da imagem, a carga concorrente da máquina, os limites do Docker e a política de autenticação devem ser registrados com os resultados.
