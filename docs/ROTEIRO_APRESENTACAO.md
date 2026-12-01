# Roteiro de apresentação do Sauron — 30 minutos

Este roteiro acompanha uma demonstração preparada com dados fictícios. Os
resultados dependem dos dados, versões e premissas disponíveis no momento.
Não apresente informações reais, credenciais ou dados pessoais em público.

## Antes de começar

- Confirme que aplicação, agendador, banco e acesso ao painel estão operacionais.
- Tenha uma conta de demonstração e o MFA configurados, uma cópia de segurança
  verificada e conexão às fontes externas, caso pretenda demonstrá-las ao vivo.
- Prepare a Aurora normal e a conturbada em ambientes de demonstração separados.
  Confira os números que aparecem na tela e tenha capturas caso a rede falhe.
- Diferencie laboratório local, servidor real e serviço externo: um teste em um
  deles não certifica os demais. Não apresente simulações como perdas observadas.

## 0–3 min — problema e proposta

“Uma empresa não precisa apenas de uma lista de falhas: ela precisa saber quais
ativos sustentam seus serviços e quais decisões merecem atenção. O Sauron reúne
inventário, vulnerabilidades e relações de dependência para apoiar essa análise.”
Explique que é um projeto universitário e um apoio à decisão, não um scanner
universal, sistema de detecção ou garantia de conformidade.

## 3–8 min — inventário, vulnerabilidades e evidências

Abra a Aurora, mostre uma sala e um ativo, sua criticidade, fabricante, produto e
dependências. Abra uma vulnerabilidade vinculada por uma incidência. Distinga:
**CVE** identifica uma vulnerabilidade; **CVSS** descreve severidade segundo um
vetor; **EPSS** estima a probabilidade de exploração observada nos próximos 30
dias conforme o modelo FIRST; **KEV** indica inclusão no catálogo da CISA de
exploração conhecida. EPSS e KEV dependem da atualização das fontes. A presença
de CVE associada a um produto não prova que uma instalação está vulnerável:
versão, configuração e evidência precisam ser verificadas. Mostre a procedência
e os dados ausentes. Consulte uma CVE e compare com a fonte quando houver rede.

## 8–12 min — priorização e dependências

Mostre as incidências e o estado de tratamento, depois a visão de risco e o grafo.
“Cada nó representa um ativo; uma aresta representa uma dependência cadastrada.
Uma falha em um fornecedor pode afetar o dependente: a relação é uma hipótese
registrada, não uma descoberta automática da rede.” Explique criticidade e
propagação conforme a fórmula e os parâmetros efetivamente exibidos. A análise
de risco não incorpora automaticamente todas as informações de EPSS, SSVC ou
criticidade do serviço. Mostre como um dado incorreto altera a interpretação.

## 12–18 min — Monte Carlo e visualização

Apresente uma pergunta concreta: “qual distribuição de perda poderíamos observar
sob estas hipóteses?” Mostre entradas, unidade, horizonte e número de amostras;
execute a simulação e mostre a distribuição, média e percentis. P95 é o valor
abaixo do qual ficam cerca de 95% das amostras do modelo, não a certeza de uma
perda máxima. Abra o laboratório visual, varie duração, redução e câmera, e
explique que a superfície usa as amostras do cenário calculado. Compare o
cenário de referência com a hipótese de controle e explicite se o custo do
controle está incluído na visão escolhida. Variação de entradas é exploração de
hipóteses, não previsão garantida; mostre uma análise de sensibilidade.

## 18–21 min — caso real e decisão

Abra o estudo de caso existente e separe fatos públicos documentados de valores
estimados ou intervalos adotados para simular. Explique cronologia, impacto
operacional, financeiro e reputacional, SWOT e possíveis controles. Compare
cenários com e sem controle usando premissas explícitas. Um resultado parecido
com o divulgado não valida o modelo, e valores agregados reais podem incluir
custos e períodos diferentes. Mostre as fontes e datas na interface.

## 21–27 min — arquitetura e execução

Descreva o caminho de uma solicitação: navegador → Django, autenticação/MFA e
autorização → view/formulário → serviço de aplicação → modelos e banco → resposta.
Apresente `inventario/models`, `inventario/aplicacao`, `inventario/matematica`,
templates, arquivos estáticos, comandos de gerenciamento, agendador e `tests`.
O mesmo núcleo é usado por interface web e adaptações do terminal; indique os
limites concretos. O Docker Compose prepara o banco e inicia aplicação e
agendador; os dados precisam de volume e backup. PostgreSQL foi ensaiado em
laboratório: a implantação e a restauração reais dependem do servidor, de suas
credenciais e de um plano de recuperação validado. Explique migrações, auditoria
encadeada e proteção das chaves e âncoras sem revelar valores.

## 27–30 min — limitações e encerramento

“O maior ganho está em organizar evidências e discutir prioridades. Os modelos
dependem de qualidade dos dados, hipóteses, calibração e validação independente.”
Mencione falhas de rede, integrações externas, calibração financeira,
acessibilidade e homologação no servidor como itens a acompanhar. Mostre testes
executados e suas condições sem afirmar que todos os bugs foram eliminados.

## Perguntas que podem surgir

1. **CVSS alto é risco alto?** É um sinal de severidade; exposição, impacto,
   dependências e contexto também importam.
2. **EPSS é chance de a minha empresa ser invadida?** Não. É uma estimativa do
   modelo FIRST de exploração da CVE, não probabilidade específica da empresa.
3. **KEV prova comprometimento?** Não. Registra exploração conhecida da CVE,
   não infecção do ativo.
4. **Como o grafo é criado?** Pelas dependências cadastradas ou importadas; a
   qualidade e o sentido das arestas dependem das evidências fornecidas.
5. **Como interpretar P95?** Percentil das amostras sob as premissas dadas;
   cenários mais graves permanecem possíveis, e os parâmetros podem estar errados.
6. **O custo do controle está na superfície 3D?** A perda após controle nessa
   visualização exclui o custo do próprio controle; confira a comparação adequada.
7. **Simulação é previsão?** Não é garantia de futuro. É uma distribuição
   condicionada a entradas, modelo e aleatoriedade.
8. **Quantas amostras bastam?** A estabilidade depende da distribuição e da
   precisão desejada; compare execuções e avalie convergência, sobretudo na cauda.
9. **Qual a diferença entre vulnerabilidade e incidência?** A vulnerabilidade
   descreve a falha; a incidência representa sua associação a um ativo.
10. **De onde vem a probabilidade?** Das premissas e distribuições configuradas
    no modelo; diferencie observações externas, estimativas e dados sintéticos.
11. **Os cenários Aurora são reais?** A empresa e o inventário são fictícios;
    identificadores de produtos e CVEs devem ser conferidos nas fontes e versões.
12. **Como evita manipulação da auditoria?** Há cadeia autenticada e âncora; sua
    eficácia depende da proteção e verificação independentes de chave e âncora.
13. **O que acontece se perder a chave de backup?** O backup cifrado pode ficar
    inutilizável; armazene chaves separadamente e ensaie recuperação.
14. **Por que PostgreSQL?** Pode oferecer operação concorrente e recursos de
    administração, mas a escolha não elimina configuração nem migração cuidadosa.
15. **Já está tudo migrado no servidor?** Isso exige validação no ambiente real;
    ensaios em laboratório não comprovam implantação nem recuperação operacionais.
16. **Como sabe que funciona?** Relate testes automatizados e ensaios reais com
    suas condições; testes reduzem incerteza, não provam ausência de defeitos.
17. **Como trata dados de terceiros?** Minimize dados, restrinja permissões,
    retenção e acesso, proteja backups e avalie os requisitos aplicáveis.
18. **O que faria a seguir?** Homologação no servidor, restauração de ponta a
    ponta, monitoramento e calibração com dados autorizados e revisados.

Consulte [documentação](README.md), [roadmap](ROADMAP_ATUAL.md) e
[validação da entrega](VALIDACAO_ENTREGA_2026-12-01.md) para detalhes e limites.
