# Integração do hub: ensaio local de 22/12/2026

O ensaio verificou o código no commit `3b9926c`, na branch
`evolucao-rastreabilidade-contexto`. A aplicação continua sendo um projeto Django
com banco compartilhado por instalação. As mudanças adicionam navegação e
passagem limitada de contexto; não implementam multiempresa ou serviços separados.

## Verificações

* Suíte Django completa em SQLite descartável: **1.041 testes, 23 ignorados,
  nenhuma falha**, em aproximadamente 260 segundos. Foi usada a imagem local
  `alethion-qualidade-20261213:local`, com Python 3.12 e código montado somente
  para leitura, sem rede externa. Os testes ignorados incluem dependências de
  ambiente ou fixtures não disponíveis; não equivalem a testes aprovados.
* Suíte Django completa em PostgreSQL 16 descartável, no commit `2a94e19`:
  **1.043 testes, 5 ignorados, nenhuma falha**, em aproximadamente 654 segundos.
  O PostgreSQL e o cliente de testes usaram rede interna sem portas publicadas;
  os recursos temporários foram removidos. O banco temporário não usou TLS e a
  conta possuía privilégios para criar bancos de teste; não representa o perfil
  operacional nem a infraestrutura do servidor universitário.
* Os conjuntos direcionados a fila/scanner, ficha de serviço, perfis de scanner,
  relações com serviços e passagem de ativo para cenário financeiro passaram em
  SQLite e PostgreSQL 16 descartáveis. No ensaio de perfis, a fixture externa
  oficial não estava disponível e o teste correspondente foi ignorado.
* Ruff passou nos arquivos Python alterados em cada etapa. O resultado de CI do
  GitHub deve ser consultado para cada commit; não é inferido deste ensaio local.
* Após a suíte completa, foi acrescentado e executado em ambos os bancos um
  teste integrado com CSRF ativo e relatório sintético. Ele percorre ficha,
  prévia e confirmação do scanner, relatório, serviço, fila e formulário
  financeiro, verificando que acesso às telas não cria decisões ou cenários.
  Esse teste adicional não integra a contagem de 1.041 acima.
* Outro teste posterior cria uma conta sintética para cada etapa dos percursos,
  concede as permissões declaradas e verifica que a rota anunciada abre. Passou
  nos dois bancos; não demonstra todos os perfis ou combinações de permissão.

## Percursos exercitados

O relatório de scanner leva à ficha do ativo, a serviços declarados e à revisão
de achados; a revisão pode abrir a incidência exata na fila. A ficha de serviço
leva à fila com serviço e incidência selecionados, e sinaliza listas truncadas.
A ficha de ativo pode sugerir o ativo em importação de scanner ou na criação de
um cenário financeiro. Seleções são conferidas nos formulários; nenhuma delas
cria automaticamente uma decisão ou uma simulação.

O catálogo descreve os perfis Trivy, OSV-Scanner e Grype separadamente. Esses
perfis são importações offline delimitadas; os testes sintéticos não comprovam
compatibilidade geral com arquivos de todas as versões dessas ferramentas.

## Fora do alcance

Não foram feitas avaliação com pessoas, homologação no servidor universitário
ou teste de capacidade em produção nesta etapa. Dados organizacionais reais,
conexões externas e isolamento entre
organizações não foram validados. Os testes reduzem o risco de regressão, mas
não demonstram ausência de defeitos nem usabilidade em contexto real.
