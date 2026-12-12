# Redirecionamentos das fontes de CVE

O cliente de CISA KEV, NVD e FIRST validava o destino inicial, mas o cliente
HTTP padrão podia seguir um redirecionamento para outra origem. Se uma fonte ou
intermediário conseguisse fornecer essa resposta, a requisição poderia alcançar
outro destino e a chave NVD fornecida na consulta poderia ser encaminhada.
Isso descreve uma possibilidade no código anterior; não há evidência aqui de
que tenha ocorrido acesso indevido ou vazamento.

O cliente agora aceita redirecionamentos apenas para o **mesmo hostname HTTPS**
na porta padrão ou 443, sem usuário ou senha embutidos na URL. Outros destinos
são recusados, inclusive outro hostname que também esteja na lista de fontes.
A mudança não modifica os dados de cache nem comprova a segurança de proxies,
DNS, servidores de origem ou de uma instalação em operação. Se uma fonte
oficial mudar para outro hostname, a sincronização pode falhar até a alteração
ser analisada; não libere redirecionamentos indiscriminadamente.

Em 12/12/2026, um transporte simulado confirmou a recusa antes de enviar uma
chave fictícia a outras origens e aceitou redirecionamento HTTPS no mesmo host.
Quarenta e cinco testes direcionados passaram em cada banco, SQLite e
PostgreSQL descartável. Uma consulta pública sem credenciais ao cliente
atualizado obteve respostas de CISA KEV, NVD e FIRST. Esse resultado é pontual,
não garante disponibilidade futura nem valida a rede do servidor universitário.
