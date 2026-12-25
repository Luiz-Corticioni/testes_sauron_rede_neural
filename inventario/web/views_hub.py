"""Catálogo consultivo de capacidades existentes, sem testes de conectividade."""
from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from inventario.aplicacao.documentos import ESCRITA as DOCUMENTOS_ESCRITA, LEITURA as DOCUMENTOS_LEITURA
from inventario.aplicacao.observacoes import IMPORTAR as IMPORTAR_OBSERVACOES, LEITURA as OBSERVACOES
from inventario.aplicacao.tickets import PERMISSOES_TICKET
from inventario.hub.modulos import modulos_visiveis, percursos_visiveis
from inventario.dominio.contrato_scanner import PERFIS_SCANNER
from inventario.models import RegistroAuditoria, TicketRemediacao


@require_GET
def catalogo(request):
    usuario = request.user
    visiveis = modulos_visiveis(usuario)
    integracoes = []
    if usuario.has_perms(DOCUMENTOS_LEITURA):
        pode_importar = usuario.has_perms(DOCUMENTOS_ESCRITA)
        for perfil in PERFIS_SCANNER:
            integracoes.append({'titulo': perfil.nome, 'estado': 'Importação de arquivos offline',
                'detalhe': perfil.detalhe, 'rota': 'scanner_importar' if pode_importar else None,
                'formato': perfil.codigo if pode_importar else None})
    if usuario.has_perms(OBSERVACOES):
        habilitado = settings.SAURON_IMPORTACAO_OBSERVACOES_ENABLED
        integracoes.append({'titulo': 'Observações e Wazuh',
            'estado': 'Importação offline habilitada' if habilitado else 'Importação offline desativada',
            'detalhe': 'Wazuh usa arquivos importados; a configuração não comprova conexão nem homologação externa.',
            'rota': 'observacoes_lista'})
    if usuario.has_perms(PERMISSOES_TICKET):
        for codigo, titulo, habilitado in [('jira', 'Jira', settings.SAURON_TICKETS_JIRA_ENABLED),
                                           ('glpi', 'GLPI', settings.SAURON_TICKETS_GLPI_ENABLED)]:
            tentativa = TicketRemediacao.objects.filter(provedor=codigo).order_by('-criado_em', '-pk').first()
            integracoes.append({'titulo': titulo, 'estado': 'Habilitado na configuração' if habilitado else 'Desativado na configuração',
                'detalhe': 'Configuração não comprova credenciais válidas, conectividade ou homologação.', 'rota': None,
                'tentativa': tentativa, 'possui_tentativas': True})
    historico = []
    if usuario.has_perm('inventario.view_registroauditoria'):
        if usuario.has_perms(DOCUMENTOS_LEITURA):
            historico.append(_ultimo_evento_importacao('Scanner',
                Q(acao='IMPORTAR_SCANNER', entidade='RelatorioScanner') |
                Q(acao='FALHA_SCANNER', entidade='ImportacaoScanner')))
        if usuario.has_perms(OBSERVACOES):
            historico.append(_ultimo_evento_importacao('Observações',
                Q(acao='IMPORTAR_OBSERVACOES', entidade='ObservacaoImportada') |
                Q(acao='FALHA_OBSERVACOES', entidade='ImportacaoObservacoes')))
    resposta = render(request, 'inventario/hub_catalogo.html', {'modulos': visiveis, 'integracoes': integracoes,
        'percursos': percursos_visiveis(usuario), 'historico_fontes': historico})
    resposta['Cache-Control'] = 'no-store'
    return resposta


def _ultimo_evento_importacao(nome, filtros):
    evento = RegistroAuditoria.objects.filter(filtros).order_by('-ocorrido_em', '-pk').first()
    return {'nome': nome, 'evento': evento, 'resultado': (
        'Falha registrada' if evento and evento.acao.startswith('FALHA_') else 'Importação confirmada')}


@require_GET
def modulo(request, slug):
    area = next((item for item in modulos_visiveis(request.user) if item['slug'] == slug), None)
    if area is None:
        raise Http404('Área não disponível.')
    resposta = render(request, 'inventario/hub_modulo.html', {'modulo': area})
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
