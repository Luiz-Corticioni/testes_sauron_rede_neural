# Ensaio com relatórios Trivy reais — 06/12/2026

## Escopo e procedência

O alvo foi um diretório de laboratório criado para este ensaio, sem sistemas
ou dados de terceiros. O Trivy 0.76.2, executado na imagem local
`aquasec/trivy:0.76.2`, analisou um arquivo `requirements.txt`. No primeiro
scan ele declarava `Flask==0.12.2` e `urllib3==1.24`; no segundo, apenas a
versão declarada de urllib3 mudou para `2.2.3`. Os pacotes não foram instalados
nem executados. O Trivy advertiu que não encontrou `site-packages`, e a detecção
de licenças foi ignorada; o ensaio foi de vulnerabilidades.

Os dois scans usaram `fs --scanners vuln --format json`, o mesmo alvo
`requirements.txt`, classe `lang-pkgs`, tipo `pip` e a mesma base. A segunda
execução foi sem rede e com `--skip-db-update`. A base registrava `UpdatedAt`
2026-12-06T13:05:18Z. A data é metadado da base, não garantia de completude.

| Relatório | Data UTC | SHA-256 | Achados reconhecidos |
|---|---|---|---:|
| Anterior | 2026-12-06T18:36:36Z | `c93d65ee739cf7b3402b5eca3e5adc017a1379a29de42e6c7a529bbcf4dab31a` | 17 |
| Atual | 2026-12-06T18:37:00Z | `dbacae43990745f25197b0a58e17528fc1386d01e5d53318ada9d9064fdf2065` | 12 |

Os arquivos originais ficaram fora do repositório, no diretório local de
laboratório `trivy-lab`; não são dados de produção. Nenhum achado foi ignorado.
Os arquivos completos, e não uma versão adaptada ou editada, foram importados.

Em 14/12/2026, o ensaio foi repetido no commit `0eb8501` em SQLite temporário
e PostgreSQL 16 descartável, com os arquivos originais montados somente para
leitura e hashes conferidos. O teste posterior também exige esses hashes para
evitar confundir outros relatórios com este par. O hash identifica os bytes;
não autentica a origem nem prova cobertura de outro ambiente.

O teste estendido foi executado em SQLite e PostgreSQL com o código da aplicação
`b8bec95`. Ele usa também uma incidência e um serviço fictícios para vincular
a revisão inconclusiva a uma decisão de investigar, conferir o hash do relatório
e abrir a incidência na fila filtrada pelo serviço. A decisão não muda o estado
da incidência. As contas continuam fictícias e a associação do ativo ao serviço
é declarada; esse percurso não demonstra exploração ou impacto real.

## Resultado do fluxo

A comparação resultou em **8 adicionados, 4 persistentes e 13 ausentes**,
contando CVE, pacote e versão exatos. Os conjuntos foram conferidos também a
partir dos arquivos JSON originais. Como a versão do urllib3 mudou, a versão
antiga pode aparecer ausente e a nova adicionada para a mesma CVE: os números
não significam que 13 vulnerabilidades foram corrigidas.

Um teste automatizado passou em SQLite e PostgreSQL 16 descartável, usando as
permissões oficiais para quatro contas fictícias: duas gerentes, uma operadora e
uma auditora. A primeira gerente gerou a prévia; a segunda não conseguiu
confirmá-la em nome da primeira. A primeira importou ambos os relatórios. A
operadora e a auditora puderam ler a comparação, mas não acessar a revisão nem
importar relatórios com as permissões padrão. A segunda gerente registrou uma
revisão inconclusiva. O teste conferiu que nenhuma incidência foi criada ou
alterada. O cliente Django autenticou as contas de teste diretamente; isso não
testou senha, MFA, interface de navegador ou uso simultâneo por pessoas reais.

Na revisão posterior das alterações, a suíte Django completa em SQLite passou:
725 testes, com 12 ignorados, incluindo este ensaio real. A primeira execução
identificou um teste de regressão de rotas sem o parâmetro da página MGM; ele
foi atualizado e a suíte repetida. Os testes dirigidos da etapa também passaram
em PostgreSQL descartável. Nenhuma dessas verificações homologa o servidor real.

Para repetir o teste, disponibilize os dois arquivos como `relatorio-antes.json`
e `relatorio-depois.json` em um diretório privado e configure
`SAURON_TRIVY_REPORTS_DIR` para ele antes de executar
`python manage.py test tests.test_trivy_relatorios_reais`. O teste é ignorado
quando a variável não está definida. A fixture foi escrita para este par de
relatórios, com um único grupo e achados reconhecidos; não é um verificador
genérico de todos os formatos ou versões de Trivy.

## Pendente: avaliação com pessoas

O ensaio não envolveu participantes humanos. Para validar o uso operacional,
recrute pessoas autorizadas, atribua contas individuais e execute em ambiente
isolado: importar e conferir prévia, comparar, revisar evidência, buscar serviço
e incidência e registrar uma decisão conforme as permissões. Peça a cada pessoa
que explique o significado de um achado ausente e registre dificuldades e
tempos sem dados sensíveis. Registre quantos participantes concluíram cada
tarefa, erros observados e recomendações, sem presumir sucesso antes do teste.
Não use contas compartilhadas nem importe relatórios de produção sem autorização.
