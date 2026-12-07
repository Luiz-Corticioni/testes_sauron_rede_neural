"""Catálogo consultivo de capacidades existentes, sem testes de conectividade."""
from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from inventario.aplicacao.cobertura import LEITURA as COBERTURA
from inventario.aplicacao.documentos import ESCRITA as DOCUMENTOS_ESCRITA, LEITURA as DOCUMENTOS_LEITURA
from inventario.aplicacao.fair import LEITURA as FAIR
from inventario.aplicacao.observacoes import IMPORTAR as IMPORTAR_OBSERVACOES, LEITURA as OBSERVACOES
from inventario.aplicacao.relacoes import LEITURA as RELACOES
from inventario.aplicacao.tickets import PERMISSOES_TICKET
from inventario.aplicacao.visao_executiva import LEITURA as EXECUTIVO
from inventario.models import RegistroAuditoria


@require_GET
def catalogo(request):
    usuario = request.user
    modulos = [
        ('Inventário', 'Ativos cadastrados e seus responsáveis.', 'ativos', ('inventario.view_ativo',)),
        ('Serviços', 'Perímetros e contexto de negócio declarados.', 'servicos_negocio', (*COBERTURA, 'inventario.view_serviconegocio')),
        ('Prioridades', 'Fila consultiva de incidências e decisões.', 'fila_decisoes', ('inventario.view_incidencia', 'inventario.view_ativo', 'inventario.view_vulnerabilidade')),
        ('Grafo', 'Relações declaradas e caminhos por camada.', 'grafo_relacoes', RELACOES),
        ('Cenários financeiros', 'Premissas, simulação e sensibilidade FAIR.', 'fair_lista', FAIR),
        ('Fontes', 'Atualidade e limitações dos dados locais.', 'estado_fontes', ('inventario.view_vulnerabilidade',)),
        ('Relatório executivo', 'Resumo consultivo dos registros existentes.', 'visao_executiva', EXECUTIVO),
    ]
    visiveis = [{'titulo': titulo, 'descricao': descricao, 'rota': rota}
                for titulo, descricao, rota, permissoes in modulos if usuario.has_perms(permissoes)]
    integracoes = []
    if usuario.has_perms(DOCUMENTOS_LEITURA):
        integracoes.append({'titulo': 'Trivy e OSV-Scanner', 'estado': 'Importação de arquivos offline',
            'detalhe': 'Perfis e formatos aceitos são limitados; a presença de um achado não confirma aplicabilidade.',
            'rota': 'scanner_importar' if usuario.has_perms(DOCUMENTOS_ESCRITA) else 'scanner_comparar'})
    if usuario.has_perms(OBSERVACOES):
        habilitado = settings.SAURON_IMPORTACAO_OBSERVACOES_ENABLED
        integracoes.append({'titulo': 'Observações e Wazuh',
            'estado': 'Importação offline habilitada' if habilitado else 'Importação offline desativada',
            'detalhe': 'Wazuh usa arquivos importados; a configuração não comprova conexão nem homologação externa.',
            'rota': 'observacoes_lista'})
    if usuario.has_perms(PERMISSOES_TICKET):
        for titulo, habilitado in [('Jira', settings.SAURON_TICKETS_JIRA_ENABLED), ('GLPI', settings.SAURON_TICKETS_GLPI_ENABLED)]:
            integracoes.append({'titulo': titulo, 'estado': 'Habilitado na configuração' if habilitado else 'Desativado na configuração',
                'detalhe': 'Configuração não comprova credenciais válidas, conectividade ou homologação.', 'rota': None})
    resposta = render(request, 'inventario/hub_catalogo.html', {'modulos': visiveis, 'integracoes': integracoes})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_GET
def historico_importacoes(request):
    from inventario.infraestrutura.falhas_importacao import ler as ler_diagnostico
    filtros = Q(pk__in=[])
    diagnosticos = []
    if request.user.has_perms(DOCUMENTOS_LEITURA):
        diagnosticos.append({'nome': 'Scanner', 'ultima': ler_diagnostico('scanner')})
        filtros |= Q(acao='IMPORTAR_SCANNER', entidade='RelatorioScanner') | Q(
            acao='FALHA_SCANNER', entidade='ImportacaoScanner')
    if request.user.has_perms(OBSERVACOES):
        diagnosticos.append({'nome': 'Observações', 'ultima': ler_diagnostico('observacoes')})
        filtros |= Q(acao='IMPORTAR_OBSERVACOES', entidade='ObservacaoImportada') | Q(
            acao='FALHA_OBSERVACOES', entidade='ImportacaoObservacoes')
    registros = RegistroAuditoria.objects.filter(filtros).select_related('usuario').order_by('-ocorrido_em', '-pk')
    pagina = Paginator(registros, 50).get_page(request.GET.get('page'))
    for evento in pagina:
        if evento.acao == 'IMPORTAR_SCANNER' and evento.entidade_id.isascii() and evento.entidade_id.isdecimal():
            evento.url_relatorio = reverse('scanner_detalhe', args=[evento.entidade_id])
    resposta = render(request, 'inventario/hub_historico_importacoes.html', {'pagina': pagina, 'diagnosticos': diagnosticos,
        'pode_reiniciar_scanner': request.user.has_perms(DOCUMENTOS_ESCRITA),
        'pode_reiniciar_observacoes': (settings.SAURON_IMPORTACAO_OBSERVACOES_ENABLED
                                        and request.user.has_perms(IMPORTAR_OBSERVACOES))})
    resposta['Cache-Control'] = 'no-store'
    return resposta
