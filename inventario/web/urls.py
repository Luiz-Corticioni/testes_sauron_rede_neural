from django.urls import path
from django.contrib.auth.views import LogoutView
from inventario.seguranca import LoginProtegido, proteger

from inventario.web import views
from inventario.web import views_paginas
from inventario.web import views_servicos_negocio
from inventario.web import api_v1
from inventario.web import api_credenciais
from inventario.web import views_honeypot
from inventario.web import views_fontes
from inventario.web import views_cenario_financeiro
from inventario.web import views_fair
from inventario.web import views_perdas_financeiras
from inventario.web import views_observacoes
from inventario.web import views_remediacao
from inventario.web import views_fila_decisoes, views_comparacao_trivy
from inventario.web import views_executivo
from inventario.aplicacao.visao_executiva import LEITURA as LEITURA_EXECUTIVO, EXPORTACAO as EXPORTACAO_EXECUTIVO
from inventario.aplicacao.remediacao import PERMISSOES as PERMISSOES_REMEDIACAO
from inventario.aplicacao.vex_emissao import PERMISSOES_VEX
from inventario.aplicacao.tickets import PERMISSOES_TICKET
from inventario.aplicacao.observacoes import LEITURA as LEITURA_OBSERVACOES, IMPORTAR as IMPORTAR_OBSERVACOES
from inventario.aplicacao.reconciliacao_ativo import PERMISSOES as PERMISSOES_RECONCILIACAO
from inventario.aplicacao.politica_fila import PERMISSOES as PERMISSOES_POLITICA_FILA
from inventario.aplicacao.investigacoes import LEITURA as LEITURA_INVESTIGACOES, CRIAR as CRIAR_INVESTIGACAO, REGISTRAR as REGISTRAR_INVESTIGACAO
from inventario.web import views_investigacoes
from inventario.web import views_hub
from inventario.aplicacao.retencao_observacoes import PERMISSOES as PERMISSOES_RETENCAO_OBSERVACOES
from inventario.aplicacao.fair import LEITURA as LEITURA_FAIR, ESCRITA as ESCRITA_FAIR
from inventario.web import views_documentos, views_comparacao_sbom
from inventario.web import views_scanner
from inventario.web import views_relacoes
from inventario.web import views_cobertura
from inventario.aplicacao.cobertura import LEITURA as LEITURA_COBERTURA
from inventario.aplicacao.relacoes import LEITURA as LEITURA_RELACOES
from inventario.aplicacao.documentos import LEITURA as LEITURA_DOCUMENTOS
from inventario.aplicacao.documentos import ESCRITA as ESCRITA_DOCUMENTOS
from inventario.web import views_ssvc
from inventario.aplicacao.ssvc import PERMISSOES_LEITURA
from inventario.web import views_epss
from inventario.web import views_imune
from inventario.web import views_cadastros
from inventario.web import views_visualizacoes
from inventario.web import views_comparacao
from inventario.web import views_cves
from inventario.web import views_vinculos
from inventario.web import views_analises, views_operacionais
from inventario.web import views_caso_mgm
from functools import partial
from inventario.web.views_mfa import verificar_mfa

PERMISSOES_RISCO = (
    "inventario.view_ativo",
    "inventario.view_vulnerabilidade",
    "inventario.view_incidencia",
    "inventario.view_dependencia",
)


urlpatterns = [
    path('hub/', proteger(views_hub.catalogo), name='hub_catalogo'),
    path('hub/area/<slug:slug>/', proteger(views_hub.modulo), name='hub_modulo'),
    path('hub/historico-importacoes/', proteger(views_hub.historico_importacoes, 'inventario.view_registroauditoria'), name='hub_historico_importacoes'),
    path('incidencias/<str:incidencia_id>/investigacoes/', proteger(views_investigacoes.lista, *LEITURA_INVESTIGACOES), name='investigacoes_lista'),
    path('incidencias/<str:incidencia_id>/investigacoes/criar/', proteger(views_investigacoes.criar, *CRIAR_INVESTIGACAO), name='investigacao_criar'),
    path('investigacoes/<int:pk>/', proteger(views_investigacoes.detalhe, *LEITURA_INVESTIGACOES), name='investigacao_detalhe'),
    path('investigacoes/<int:pk>/registrar/', proteger(views_investigacoes.adicionar_registro, *REGISTRAR_INVESTIGACAO), name='investigacao_registrar'),
    path("fila-decisoes/", proteger(views_fila_decisoes.fila, "inventario.view_incidencia", "inventario.view_ativo", "inventario.view_vulnerabilidade"), name="fila_decisoes"),
    path("fila-decisoes/politica/", proteger(views_fila_decisoes.politica, *PERMISSOES_POLITICA_FILA), name="politica_fila"),
    path("fila-decisoes/exportar/", proteger(views_fila_decisoes.exportar_tecnico, "inventario.view_incidencia", "inventario.view_ativo", "inventario.view_vulnerabilidade", "inventario.change_incidencia"), name="exportar_tecnico"),
    path("observacoes/comparar-trivy/", proteger(views_comparacao_trivy.comparar, *IMPORTAR_OBSERVACOES), name="comparar_trivy"),
    path("montecarlo/caso-mgm/", proteger(views_caso_mgm.caso_mgm, *PERMISSOES_RISCO), name="caso_mgm"),
    path("montecarlo/caso-mgm/documentos/<str:documento>/", proteger(views_caso_mgm.baixar_documento, *PERMISSOES_RISCO), name="caso_mgm_documento"),
    path("observacoes/retencao/", proteger(views_observacoes.retencao, *PERMISSOES_RETENCAO_OBSERVACOES), name="observacoes_retencao"),
    path("executivo/", proteger(views_executivo.painel, *LEITURA_EXECUTIVO), name="visao_executiva"),
    path("executivo/exportar/", proteger(views_executivo.baixar, *EXPORTACAO_EXECUTIVO), name="exportar_executivo"),
    path("incidencias/<str:pk>/comparar-scan/", proteger(views_remediacao.comparar, *PERMISSOES_REMEDIACAO), name="comparar_correcao"),
    path("incidencias/<str:pk>/openvex/", proteger(views_remediacao.exportar_vex, *PERMISSOES_VEX), name="emitir_vex"),
    path("incidencias/<str:pk>/ticket/", proteger(views_remediacao.ticket_web, *PERMISSOES_TICKET), name="ticket_remediacao"),
    path("tickets/<int:pk>/verificar/", proteger(views_remediacao.verificar_ticket_web, *PERMISSOES_TICKET), name="verificar_ticket"),
    path("api/v1/risco/mudancas/", api_v1.mudancas_risco, name="api_v1_mudancas_risco"),
    path("api/v1/qualidade/fontes/", api_v1.qualidade_fontes, name="api_v1_qualidade_fontes"),
    path("api/v1/qualidade/ativos/<str:pk>/", partial(api_v1.qualidade, entidade="ativo"), name="api_v1_qualidade_ativo"),
    path("api/v1/qualidade/servicos/<int:pk>/", partial(api_v1.qualidade, entidade="servico"), name="api_v1_qualidade_servico"),
    path("api/v1/credenciais/", api_credenciais.gerenciar, name="api_v1_credencial_criar"),
    path("api/v1/credenciais/<uuid:identificador>/<str:acao>/", api_credenciais.gerenciar, name="api_v1_credencial_gerenciar"),
    path('servicos-negocio/', proteger(views_servicos_negocio.lista, *LEITURA_COBERTURA, 'inventario.view_serviconegocio'), name='servicos_negocio'),
    path('servicos-negocio/novo/', proteger(views_servicos_negocio.formulario, *LEITURA_COBERTURA, 'inventario.view_serviconegocio', 'inventario.add_serviconegocio'), name='servico_negocio_novo'),
    path('servicos-negocio/<int:pk>/', proteger(views_servicos_negocio.detalhe, *LEITURA_COBERTURA, 'inventario.view_serviconegocio'), name='servico_negocio'),
    path('servicos-negocio/<int:pk>/editar/', proteger(views_servicos_negocio.formulario, *LEITURA_COBERTURA, 'inventario.view_serviconegocio', 'inventario.change_serviconegocio'), name='servico_negocio_editar'),
    path('api/olho/eventos/', proteger(views_paginas.eventos_olho, *PERMISSOES_RISCO, 'inventario.view_registroauditoria'), name='eventos_olho'),
    path('demonstracao/empresa/', proteger(views_paginas.carregar_empresa_ficticia, *PERMISSOES_RISCO), name='carregar_empresa_ficticia'),
    path('fair/', proteger(views_fair.lista, *LEITURA_FAIR), name='fair_lista'),
    path('fair/novo/', proteger(views_fair.novo, *ESCRITA_FAIR), name='fair_novo'),
    path('fair/<int:pk>/', proteger(views_fair.detalhe, *LEITURA_FAIR), name='fair_detalhe'),
    path('fair/<int:pk>/comparar/', proteger(views_fair.comparacao, *LEITURA_FAIR), name='fair_comparar'),
    path('fair/<int:pk>/sensibilidade/', proteger(views_fair.sensibilidade, *LEITURA_FAIR), name='fair_sensibilidade'),
    path('fair/<int:origem_pk>/copiar/', proteger(views_fair.novo, *ESCRITA_FAIR), name='fair_copiar'),
    path('fair/<int:pk>/execucoes/<int:execucao_id>/', proteger(views_fair.execucao, *LEITURA_FAIR), name='fair_execucao'),
    path('fair/<int:pk>/execucoes/<int:execucao_id>/baixar/', proteger(views_fair.exportar, *LEITURA_FAIR), name='fair_exportar'),
    path("cenarios-financeiros/", proteger(views_cenario_financeiro.lista, "inventario.view_ativo", "inventario.view_cenariofinanceiro"), name="cenarios_financeiros"),
    path("cenarios-financeiros/novo/", proteger(views_cenario_financeiro.novo, "inventario.view_ativo", "inventario.add_cenariofinanceiro", "inventario.view_cenariofinanceiro"), name="cenario_financeiro_novo"),
    path("cenarios-financeiros/<int:pk>/", proteger(views_cenario_financeiro.detalhe, "inventario.view_ativo", "inventario.view_cenariofinanceiro"), name="cenario_financeiro_detalhe"),
    path("cenarios-financeiros/<int:pk>/dependencias/", proteger(views_cenario_financeiro.dependencias, "inventario.view_ativo", "inventario.view_cenariofinanceiro", "inventario.view_relacaoativos"), name="cenario_financeiro_dependencias"),
    path("cenarios-financeiros/<int:pk>/compartilhado/", proteger(views_cenario_financeiro.compartilhado, "inventario.view_ativo", "inventario.view_cenariofinanceiro", "inventario.view_relacaoativos"), name="cenario_financeiro_compartilhado"),
    path("cenarios-financeiros/<int:pk>/sensibilidade/", proteger(views_cenario_financeiro.sensibilidade, "inventario.view_ativo", "inventario.view_cenariofinanceiro"), name="cenario_financeiro_sensibilidade"),
    path("cenarios-financeiros/<int:pk>/sensibilidade/<int:execucao_id>/", proteger(views_cenario_financeiro.baixar_sensibilidade, "inventario.view_ativo", "inventario.view_cenariofinanceiro"), name="cenario_financeiro_sensibilidade_baixar"),
    path("fontes/", proteger(views_fontes.painel, "inventario.view_vulnerabilidade"), name="estado_fontes"),
    path("honeypot/", proteger(views_honeypot.painel, "inventario.view_ativo", "inventario.view_sensorhoneypot", "inventario.view_eventohoneypot"), name="honeypot"),
    path("honeypot/novo/", proteger(views_honeypot.cadastrar, "inventario.view_ativo", "inventario.add_sensorhoneypot"), name="honeypot_novo"),
    path("honeypot/retencao/", proteger(views_honeypot.retencao, "inventario.view_ativo", "inventario.view_sensorhoneypot", "inventario.view_politicaretencaohoneypot", "inventario.change_politicaretencaohoneypot"), name="honeypot_retencao"),
    path("honeypot/<int:pk>/editar/", proteger(views_honeypot.cadastrar, "inventario.view_ativo", "inventario.change_sensorhoneypot"), name="honeypot_editar"),
    path("honeypot/<int:pk>/importar/", proteger(views_honeypot.importar, "inventario.view_sensorhoneypot", "inventario.add_eventohoneypot"), name="honeypot_importar"),
    path("honeypot/<int:pk>/cowrie/", proteger(views_honeypot.importar_cowrie, "inventario.view_sensorhoneypot", "inventario.add_eventohoneypot"), name="honeypot_cowrie"),
    path("honeypot/eventos/<int:pk>/revisar/", proteger(views_honeypot.revisar, "inventario.view_ativo", "inventario.view_sensorhoneypot", "inventario.view_eventohoneypot", "inventario.view_revisaoeventohoneypot", "inventario.add_revisaoeventohoneypot"), name="honeypot_revisar"),
    path("api/v1/docs/", api_v1.documentacao, name="api_v1_docs"),
    path("api/v1/openapi.json", api_v1.especificacao, name="api_v1_especificacao"),
    path("api/v1/ativos/", api_v1.ativos, name="api_v1_ativos"),
    path("api/v1/vulnerabilidades/<str:pk>/ativos/", api_v1.ativos_afetados, name="api_v1_ativos_afetados"),
    path("epss/atualizar/", proteger(views_analises.atualizar_epss, *PERMISSOES_RISCO, "inventario.change_vulnerabilidade"), name="atualizar_epss"),
    path("qualidade-relacoes/", proteger(views_cobertura.painel, *LEITURA_COBERTURA), name="qualidade_relacoes"),
    path("api/qualidade-relacoes/", proteger(views_cobertura.api, *LEITURA_COBERTURA), name="api_qualidade_relacoes"),
    path("perimetros/novo/", proteger(views_cobertura.perimetro_form, *LEITURA_COBERTURA), name="criar_perimetrorelacoes"),
    path("perimetros/<int:pk>/editar/", proteger(views_cobertura.perimetro_form, *LEITURA_COBERTURA), name="editar_perimetrorelacoes"),
    path("cobertura/revisar/", proteger(views_cobertura.revisar, *LEITURA_COBERTURA), name="revisar_cobertura"),
    path("cobertura/<int:pk>/", proteger(views_cobertura.detalhe, *LEITURA_COBERTURA), name="revisao_cobertura"),
    path("relacoes/", proteger(views_relacoes.lista, *LEITURA_RELACOES), name="relacoes"),
    path("relacoes/nova/", proteger(views_relacoes.formulario, *LEITURA_RELACOES), name="criar_relacaoativos"),
    path("relacoes/<int:pk>/", proteger(views_relacoes.detalhe, *LEITURA_RELACOES), name="relacao"),
    path("relacoes/<int:pk>/editar/", proteger(views_relacoes.formulario, *LEITURA_RELACOES), name="editar_relacaoativos"),
    path("grafo-relacoes/", proteger(views_relacoes.painel, *LEITURA_RELACOES), name="grafo_relacoes"),
    path("api/grafo-relacoes/", proteger(views_relacoes.api, *LEITURA_RELACOES), name="api_grafo_relacoes"),
    path("documentos/", proteger(views_documentos.lista, *LEITURA_DOCUMENTOS), name="documentos"),
    path("documentos/avisos/", proteger(views_documentos.avisos, *LEITURA_DOCUMENTOS), name="avisos_sbom"),
    path("documentos/avisos/<int:pk>/revisar/", proteger(views_documentos.revisao_alias, *LEITURA_DOCUMENTOS), name="revisao_alias_sbom"),
    path("documentos/comparar-sbom/", proteger(views_comparacao_sbom.comparar_web, *LEITURA_DOCUMENTOS), name="comparar_sbom"),
    path("scanner/", proteger(views_scanner.importar, *ESCRITA_DOCUMENTOS), name="scanner_importar"),
    path("scanner/comparar/", proteger(views_scanner.comparacao, *LEITURA_DOCUMENTOS), name="scanner_comparar"),
    path("scanner/aliases/", proteger(views_scanner.aliases, *LEITURA_DOCUMENTOS), name="scanner_aliases"),
    path("scanner/aliases/<int:pk>/revisar/", proteger(views_scanner.revisao_alias_scanner, *LEITURA_DOCUMENTOS), name="revisao_alias_scanner"),
    path("observacoes/", proteger(views_observacoes.lista, *LEITURA_OBSERVACOES), name="observacoes_lista"),
    path("observacoes/importar/", proteger(views_observacoes.importar_web, *IMPORTAR_OBSERVACOES), name="observacoes_importar"),
    path("observacoes/perfis/", proteger(views_observacoes.contratos, *LEITURA_OBSERVACOES), name="observacoes_contratos"),
    path("observacoes/<int:pk>/", proteger(views_observacoes.detalhe, *LEITURA_OBSERVACOES), name="observacao_detalhe"),
    path("observacoes/<int:pk>/reconciliar/", proteger(views_observacoes.reconciliar, *PERMISSOES_RECONCILIACAO), name="reconciliar_observacao"),
    path("api/observacoes/<int:pk>/", proteger(views_observacoes.api_detalhe, *LEITURA_OBSERVACOES), name="api_observacao_detalhe"),
    path("scanner/<int:pk>/", proteger(views_scanner.detalhe, *LEITURA_DOCUMENTOS), name="scanner_detalhe"),
    path("scanner/<int:pk>/arquivos/", proteger(views_scanner.arquivos, *LEITURA_DOCUMENTOS), name="scanner_arquivos"),
    path("scanner/<int:pk>/arquivos/<int:arquivo_pk>/avisos/", proteger(views_scanner.avisos_arquivo, *LEITURA_DOCUMENTOS), name="scanner_avisos_arquivo"),
    path("scanner/<int:pk>/arquivos/<int:arquivo_pk>/indexar-aliases/", proteger(views_scanner.indexar_aliases, *ESCRITA_DOCUMENTOS), name="indexar_aliases_scanner"),
    path("scanner/<int:pk>/achados/<int:indice>/revisar/", proteger(views_scanner.revisao, *ESCRITA_DOCUMENTOS), name="scanner_revisao"),
    path("scanner/<int:pk>/achados/<int:indice>/historico/", proteger(views_scanner.historico, *LEITURA_DOCUMENTOS), name="scanner_historico"),
    path("scanner/<int:pk>/achados/<int:indice>/componentes/<int:componente_id>/fontes/", proteger(views_scanner.fontes_componente, *LEITURA_DOCUMENTOS), name="scanner_fontes_componente"),
    path("documentos/<int:pk>/", proteger(views_documentos.detalhe, *LEITURA_DOCUMENTOS), name="documento"),
    path("documentos/<int:pk>/baixar/", proteger(views_documentos.baixar, *LEITURA_DOCUMENTOS), name="baixar_documento"),
    path("incidencias/<str:pk>/ssvc/", proteger(views_ssvc.painel, *PERMISSOES_LEITURA), name="ssvc_incidencia"),
    path("vulnerabilidades/<str:pk>/epss/", proteger(views_epss.historico, "inventario.view_vulnerabilidade"), name="historico_epss"),
    path("comparar-cvss/", proteger(views_comparacao.comparacao, "inventario.view_vulnerabilidade"), name="comparar_cvss"),
    path("guia/", views_comparacao.guia, name="guia"),
    path("incidencias/<str:pk>/revisar/", proteger(views_operacionais.decidir_pendencia_web, "inventario.change_incidencia"), name="decidir_pendencia"),
    path("mfa/", verificar_mfa, name="mfa"),
    path("montecarlo/", proteger(views_analises.montecarlo, *PERMISSOES_RISCO), name="montecarlo"),
    path("api/montecarlo/", proteger(views_analises.api_montecarlo, *PERMISSOES_RISCO), name="api_montecarlo"),
    path("api/montecarlo/incidencias/", proteger(views_analises.buscar_incidencias_montecarlo, *PERMISSOES_RISCO), name="buscar_incidencias_montecarlo"),
    path("api/montecarlo/comparacoes/", proteger(views_analises.guardar_comparacao_montecarlo, *PERMISSOES_RISCO, 'inventario.change_incidencia'), name="guardar_comparacao_montecarlo"),
    path("api/montecarlo/comparacoes/<int:pk>/", proteger(views_analises.baixar_comparacao_montecarlo, *PERMISSOES_RISCO), name="baixar_comparacao_montecarlo"),
    path("api/montecarlo/v2/", proteger(views_analises.api_montecarlo_v2, *PERMISSOES_RISCO, "inventario.view_relacaoativos"), name="api_montecarlo_v2"),
    path("montecarlo/v2/", proteger(views_analises.montecarlo_v2, *PERMISSOES_RISCO, "inventario.view_relacaoativos"), name="montecarlo_v2"),
    path("perdas-financeiras/", proteger(views_perdas_financeiras.perdas, "inventario.view_ativo", "inventario.view_incidente", "inventario.view_perdafinanceira"), name="perdas_financeiras"),
    path("perdas-financeiras/incidente/", proteger(views_perdas_financeiras.incidente_historico, "inventario.view_ativo", "inventario.view_incidente", "inventario.add_incidente", "inventario.view_perdafinanceira"), name="perda_incidente_historico"),
    path("api/impacto/", proteger(views_analises.api_impacto,
         "inventario.view_ativo", "inventario.view_dependencia"), name="api_impacto"),
    path("api/risco/diagnostico/", proteger(views_analises.api_diagnostico,
         *PERMISSOES_RISCO), name="api_diagnostico_linear"),
    path('api/cves/sugestoes/', proteger(views_cves.api_sugestoes_cves, 'inventario.view_vulnerabilidade'), name='api_sugestoes_cves'),
    path('api/cves/consultar/', proteger(views_cves.api_consultar_cves, 'inventario.view_vulnerabilidade'), name='api_consultar_cves'),
    path("mapa/", proteger(views_visualizacoes.mapa, *PERMISSOES_RISCO), name="mapa"),
    path("matrizes/", proteger(views_visualizacoes.matrizes, *PERMISSOES_RISCO), name="matrizes"),
    path(
        "prioridades/",
        proteger(views_visualizacoes.prioridades, *PERMISSOES_RISCO),
        name="prioridades",
    ),
    path(
        "imune/",
        proteger(
            views_imune.painel,
            "inventario.view_sugestaoimune",
            "inventario.view_anticorpo",
            "inventario.view_tolerancia",
        ),
        name="imune",
    ),
    path(
        "imune/ciclo/",
        proteger(views_imune.ciclo, "inventario.change_incidencia"),
        name="imune_ciclo",
    ),
    path(
        "imune/<int:pk>/decidir/",
        proteger(views_imune.decidir, "inventario.decidir_sugestao_imune"),
        name="imune_decidir",
    ),
    path(
        "alertas/",
        proteger(
            views.alertas,
            "inventario.view_alerta",
            "inventario.view_incidencia",
            "inventario.view_ativo",
            "inventario.view_vulnerabilidade",
        ),
        name="alertas",
    ),
    path(
        "alertas/<int:pk>/reconhecer/",
        proteger(views.reconhecer_alerta_web, "inventario.reconhecer_alerta"),
        name="reconhecer_alerta",
    ),
    path(
        "incidencias/<str:pk>/decisao/",
        proteger(views.status_incidencia_web, "inventario.change_incidencia"),
        name="status_incidencia_web",
    ),
    path("software/", proteger(views.software, "inventario.view_software"), name="software"),
    path("importar/", proteger(views.importar_ativos, "inventario.add_ativo"), name="importar"),
    path("exportar/<str:colecao>.csv", views.exportar_colecao_csv, name="exportar_colecao_csv"),
    path("entrar/", LoginProtegido.as_view(), name="entrar"),
    path("sair/", LogoutView.as_view(), name="sair"),
    path(
        "auditoria/",
        proteger(views.auditoria, "inventario.view_registroauditoria"),
        name="auditoria",
    ),
    path(
        "api/auditoria/verificar/",
        proteger(views.api_verificar_auditoria, "inventario.view_registroauditoria"),
        name="api_verificar_auditoria",
    ),
    path(
        "incidencias/<str:pk>/status/",
        proteger(views.alterar_status_incidencia, "inventario.change_incidencia"),
        name="alterar_status_incidencia",
    ),
    path("", proteger(views.dashboard, *PERMISSOES_RISCO), name="dashboard"),
    path("ativos/", proteger(views.listar_ativos, "inventario.view_ativo"), name="ativos"),
    path("ativos/novo/", proteger(views.criar_ativo, "inventario.add_ativo"), name="criar_ativo"),
    path("ativos/<str:pk>/vulnerabilidades/vincular/", proteger(
        views_vinculos.vincular, "inventario.view_ativo", "inventario.view_vulnerabilidade",
        "inventario.add_incidencia"), name="vincular_vulnerabilidade_ativo"),
    path("ativos/<str:pk>/vulnerabilidades/cadastrar/", proteger(
        views_vinculos.cadastrar, "inventario.view_ativo", "inventario.view_vulnerabilidade",
        "inventario.add_vulnerabilidade", "inventario.add_incidencia"), name="cadastrar_vulnerabilidade_ativo"),
    path("ativos/<str:pk>/dependencias/nova/", proteger(
        views_vinculos.dependencia, "inventario.view_ativo", "inventario.add_dependencia"),
        name="dependencia_ativo"),
    path(
        "ativos/<str:pk>/",
        proteger(views.detalhe_ativo, "inventario.view_ativo"),
        name="detalhe_ativo",
    ),
    path(
        "vulnerabilidades/",
        proteger(views.listar_vulnerabilidades, "inventario.view_vulnerabilidade"),
        name="vulnerabilidades",
    ),
    path(
        "vulnerabilidades/nova/",
        proteger(views.criar_vulnerabilidade, "inventario.add_vulnerabilidade"),
        name="criar_vulnerabilidade",
    ),
    path("modo-euler/", proteger(views.modo_euler, *PERMISSOES_RISCO), name="modo_euler"),
    path("cves/", proteger(views.menu_cves, "inventario.view_vulnerabilidade"), name="cves"),
    path(
        "exportar/ativos.csv",
        proteger(views.exportar_ativos_csv, "inventario.view_ativo"),
        name="exportar_ativos_csv",
    ),
    path("api/saude/", views.api_saude, name="api_saude"),
    path("api/saude/detalhe/", proteger(views.api_saude_detalhe, "inventario.view_registroauditoria"), name="api_saude_detalhe"),
    path("api/ativos/", proteger(views.api_ativos, "inventario.view_ativo"), name="api_ativos"),
    path("api/risco/", proteger(views.api_risco, *PERMISSOES_RISCO), name="api_risco"),
    path(
        "api/risco/simular/",
        proteger(views.api_simular_risco, *PERMISSOES_RISCO),
        name="api_simular_risco",
    ),
    path(
        "api/risco/historico/",
        proteger(views.api_historico_risco, *PERMISSOES_RISCO),
        name="api_historico_risco",
    ),
    path("api/cvss/", proteger(views.api_cvss, "inventario.view_vulnerabilidade"), name="api_cvss"),
    path(
        "api/cves/kev/", proteger(views.api_kev, "inventario.view_vulnerabilidade"), name="api_kev"
    ),
    path(
        "api/cves/<str:cve_id>/",
        proteger(views.api_nvd, "inventario.view_vulnerabilidade"),
        name="api_nvd",
    ),
]

# Todas as mutações exigem permissão própria; GET só apresenta formulário/confirmação.
for cadastro, (modelo, _, destino, _) in views_cadastros.CADASTROS.items():
    for acao, permissao, handler, sufixo in (
        ("editar", "change", views_cadastros.formulario, "editar/"),
        ("remover", "delete", views_cadastros.exclusao, "remover/"),
    ):
        urlpatterns.append(
            path(
                f"{destino}/<str:pk>/{sufixo}",
                proteger(partial(handler, cadastro=cadastro), f"inventario.{permissao}_{cadastro}"),
                name=f"{acao}_{cadastro}",
            )
        )
    if cadastro in {"incidencia", "dependencia", "sala"}:
        urlpatterns.extend(
            [
                path(
                    f"{destino}/",
                    proteger(
                        partial(views_cadastros.listar_relacoes, cadastro=cadastro),
                        f"inventario.view_{cadastro}",
                    ),
                    name=destino,
                ),
                path(
                    f"{destino}/novo/",
                    proteger(
                        partial(views_cadastros.formulario, cadastro=cadastro),
                        f"inventario.add_{cadastro}",
                    ),
                    name=f"criar_{cadastro}",
                ),
            ]
        )
