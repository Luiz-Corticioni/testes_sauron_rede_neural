# Exportação da análise de sensibilidade

Na página de sensibilidade de um cenário financeiro, preencha a origem
declarada das faixas, pelo menos um intervalo, a quantidade de sorteios e a
semente. O botão **Calcular e baixar JSON** executa o cálculo com os valores
atuais do formulário e envia um arquivo com:

- Premissas do cenário, incluindo origem e data de referência declaradas.
- Proveniência declarada por grupo (probabilidade, duração e custos), quando
  informada: origem, tipo, confiança, responsável e data. É uma fotografia
  opcional; cenários antigos permanecem sem esses detalhes.
- Faixas, origem declarada para elas e resultados de cada variação individual.
- Número de amostras, semente, versões dos modelos, Python e NumPy.
- Observações do processo e hashes dos três arquivos imediatamente antes e
  depois do cálculo, com estado de alteração detectada ou indisponibilidade.
- Hashes de objetos de código de funções selecionadas carregadas no processo,
  antes e depois da análise; o estado informa mudanças ou indisponibilidade.
- SHA-256 de três arquivos do modelo presentes em disco na exportação; se não
  puderem ser lidos, o resultado informa indisponibilidade.
- Avisos e componentes de qualidade retornados pela análise.
- Identificadores opcionais declarados de commit e imagem e resumo das
  migrações registradas no banco no momento da exportação.

O arquivo pode conter informações sensíveis: proteja-o e compartilhe-o apenas
com pessoas autorizadas. Ele não é assinado, não garante integridade nem prova
que a fonte informada foi verificada. Baixar não guarda a análise no Sauron.
O diagnóstico das simulações e das análises de sensibilidade também indica quantos dos três grupos
de premissas têm proveniência declarada e quais faltam. Essa contagem não valida
as declarações, e não altera os valores simulados.
Usuários com permissão de cadastrar cenário podem escolher **Calcular e guardar
análise**: o Sauron registra as premissas, faixas, resultado, versões e autor,
gera evento de auditoria e permite baixar até as dez análises recentes. A
gravação é recusada se o cenário mudar durante o cálculo. Esses registros entram
no backup lógico; não são assinados nem provam a validade das premissas.

Conserve a versão exata do código e o ambiente de execução. Os hashes são de
uma seleção limitada de arquivos em disco nos momentos da leitura: não incluem
o código, não comprovam que ele estava carregado durante o cálculo, não cobrem
todas as dependências e não autenticam a origem. O código pode mudar durante a
execução, inclusive entre as duas leituras. A ausência de alteração detectada
não prova que o ambiente permaneceu íntegro. As versões e arquitetura são
observações do processo, não a identidade verificada da imagem Docker. Os hashes
de funções incluem apenas objetos de código selecionados e dependem da versão
do Python e de metadados de compilação; não abrangem valores globais, argumentos
padrão, código nativo ou todas as dependências e não autenticam o processo.
Análises
antigas não têm a nova rastreabilidade retroativamente. Uma mesma semente não
garante resultados idênticos em todo ambiente.

Para comparar os identificadores de uma análise nova com o processo local, no
mesmo ambiente de instalação do Alethion execute:

```sh
python manage.py verificar_ambiente_sensibilidade /caminho/analise.json
```

O comando lê o arquivo sem exibir suas premissas e retorna erro se algum
indicador divergir ou estiver indisponível. Ele também rejeita campos JSON
duplicados e constantes não finitas explícitas, inclusive em objetos aninhados.
Também rejeita valores com expoente que excedem a representação finita do
processo, mesmo quando a notação é JSON válida.
Nas análises individuais, exige ainda as versões de modelo suportadas e
quantidade e semente dentro dos limites do cálculo. Isso valida o formato
declarado, não o resultado numérico nem a autenticidade do documento.
Análises anteriores ao identificador
versionado de funções não podem ser verificadas por esse método. Compatibilidade dos campos
verificados não autentica o JSON ou a imagem, nem prova que o recálculo terá o
mesmo resultado; conserve também o artefato original e as dependências.

Opcionalmente, o operador pode configurar `SAURON_REVISAO_DECLARADA` com um
commit Git completo em hexadecimal minúsculo (40 caracteres) e
`SAURON_IMAGEM_SHA256_DECLARADO` com `sha256:` seguido de 64 caracteres
hexadecimais minúsculos. Os valores são declarações do operador, não são
verificados contra o código, o Docker ou um registro externo. Deixe-os vazios
quando não houver certeza: formatos inválidos são registrados como ausentes.
O resumo das migrações identifica apenas nomes registrados pelo Django no banco
no momento da exportação; não verifica o conteúdo das migrações, integridade do
esquema, ou seu estado durante o cálculo. O nome e as credenciais do banco não
são exportados. Falha na leitura e registros antigos aparecem como indisponíveis.

Para exigir também a comparação desses indicadores, use:

```sh
python manage.py verificar_ambiente_sensibilidade /caminho/analise.json --implantacao
```

Com essa opção, qualquer indicador ausente ou divergente causa erro. A ausência
da opção mantém o comportamento para exportações antigas. A igualdade entre
declarações e resumos não autentica o arquivo nem prova qual imagem executou a
análise; é necessária uma verificação externa independente para essa garantia.
Para análises conjuntas novas, o comando compara Python, NumPy, arquivos em
disco e três funções selecionadas. Análises conjuntas anteriores ao registro de
funções são sinalizadas como indisponíveis nesse item.
As análises conjuntas mais recentes também registram, antes e depois do cálculo,
versões de Python, Django e NumPy, implementação Python e arquitetura observadas
no processo. O comando exige que esses registros estejam completos e coincidam
com o processo atual; para análises anteriores, esse indicador fica indisponível.
Essas informações não identificam a imagem nem autenticam o ambiente.

Os valores são simulações condicionadas a hipóteses, não previsões. A análise
varia uma premissa por vez e não é uma análise global de sensibilidade. A
probabilidade informada é específica da hipótese, não o EPSS da vulnerabilidade.

## Verificação local — 06/12/2026

Os testes de cenário financeiro e backup foram executados em SQLite e em
PostgreSQL 16 descartável. Os testes reconstruíram o cálculo-base a partir das
premissas e da semente exportadas, verificaram as faixas recalculadas, a
gravação e a leitura do histórico, permissões, auditoria e o cabeçalho
`no-store`. A execução não validou as premissas contra dados reais nem implantou
o recurso no servidor universitário.
