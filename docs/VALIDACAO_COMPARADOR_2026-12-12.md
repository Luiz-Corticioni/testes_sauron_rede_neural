# Validação local do comparador — 12/12/2026

Este registro descreve testes locais e pipelines da branch de evolução. Não
afirma implantação na `main`, no servidor universitário, nem ausência de
defeitos. Verifique o commit e o resultado do CI da versão que pretende usar.

## Evidências

- Na base `82a57c6`, a suíte completa executou **889 testes** em SQLite e
  PostgreSQL descartáveis: SQLite passou com 17 ignorados; PostgreSQL passou com
  4 ignorados. `manage.py check` e `makemigrations --check` passaram. A
  execução correspondente no [GitHub Actions](https://github.com/Luiz-Corticioni/testes_sauron_rede_neural/actions/runs/49015664677)
  também terminou com sucesso. Testes ignorados permanecem fora da evidência.
- Depois dessa base, testes direcionados passaram para restauração direta em
  PostgreSQL de uma comparação, restauração de análises de sensibilidade,
  identificadores das funções conjuntas, histórico do gráfico e cabeçalhos de
  cache. Eles não substituem repetir a suíte completa na revisão escolhida.
- Os scripts JavaScript do painel e da busca passaram com respostas simuladas;
  testes Django verificaram permissões, gravação, download e dados incompatíveis
  em SQLite e PostgreSQL. Não são avaliação de acessibilidade com usuários.
- Na base `c9e8b06`, uma prévia local descartável com Aurora fictícia e TOTP
  sintético permitiu capturar duas alternativas, guardá-las, recarregar, reabrir
  o gráfico histórico e iniciar um novo par sem reutilizar o anterior. O teste
  verificou os estados e valores expostos no navegador; não avaliou todos os
  elementos visuais ou cenários operacionais.
- O [benchmark de busca](BENCHMARK_BUSCA_MONTECARLO.md) usa até 50 mil
  incidências sintéticas, sem TLS, rede ou concorrência real.
- A [avaliação pública EPSS/KEV](AVALIACAO_PUBLICA_EPSS_KEV.md) usa arquivos
  fixados por revisão e quatro janelas exploratórias. Ela não valida a fila ou
  o modelo financeiro do Alethion.

Os testes completos usaram a imagem local com Django 5.2.20, fonte montada do
checkout e PostgreSQL 16 em rede Docker descartável. A restauração testou bancos
de laboratório e não recuperou arquivos externos, chaves ou âncoras reais.
Homologação na universidade, avaliação com usuários, integração externa e
calibração financeira seguem pendentes.
