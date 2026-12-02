# Acesso HTTP em rede privada

Este modo opcional atende ao acesso direto em `http://10.0.99.150:2280/`.
HTTP não cifra senhas, códigos MFA ou sessões. Use-o somente na rede privada
autorizada; para acesso pela internet ou redes não confiáveis, prefira HTTPS.
A lista de hosts do Django valida o endereço solicitado, não filtra IPs clientes.
VPN, roteamento e firewall também determinam quem pode se conectar.

Na instalação existente, preserve o `.env`, as chaves, o nome do projeto Compose
e os volumes. Edite as linhas abaixo no `.env` existente; não as duplique:

```dotenv
SAURON_ALLOWED_HOSTS=localhost,127.0.0.1,10.0.99.150
SAURON_CSRF_TRUSTED_ORIGINS=http://10.0.99.150:2280
SAURON_HTTP_REDE_PRIVADA=1
SAURON_SECURE_COOKIES=0
SAURON_SSL_REDIRECT=0
SAURON_HSTS_PRELOAD=0
SAURON_BIND_ADDRESS=10.0.99.150
SAURON_PORT=2280
```

`10.0.99.150` deve estar configurado numa interface do servidor, e a porta 2280
deve estar livre. Use os mesmos arquivos `-f` e o mesmo nome de projeto da
instalação existente. O Compose padrão agora permite alterar interface e porta
por variáveis; seus valores padrão continuam `127.0.0.1:2228`. O modo HTTP
somente aceita hosts IPv4 privados explícitos e origens HTTP declaradas; nomes
DNS, IPs públicos e `*` continuam recusados. Desative-o para a configuração HTTPS.

Se a instalação usar `compose.postgres.yaml`, configure também
`SAURON_POSTGRES_PORT=2280`: esse arquivo usa essa variável para a porta web,
com padrão 2229. A alteração de porta não migra dados entre SQLite e PostgreSQL.

Depois de fazer backup verificado e atualizar o código, no servidor:

```sh
# Acrescente as opções -p e -f usadas na instalação existente, se houver.
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=100 preparar sauron agendador
curl -fsS http://10.0.99.150:2280/api/saude/
```

De outro computador com rota à rede, acesse `http://10.0.99.150:2280/` e teste
login/MFA e um formulário. Alterar `.env` exige recriar os contêineres; `restart`
sozinho não recarrega seu conteúdo. Confira regras do firewall com o responsável.
Se o navegador tiver uma política HSTS anterior para esse endereço, pode forçar
HTTPS mesmo com a aplicação configurada para HTTP. Sem acesso ao servidor e a um
segundo computador, a conectividade de ponta a ponta não pode ser comprovada.
