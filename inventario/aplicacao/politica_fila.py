"""Limiar versionado para a fila; a ordem das regras é definida no código."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction

from inventario.aplicacao.autorizacao import exigir
from inventario.infraestrutura.auditoria import registrar_evento, travar_escrita, usar_usuario
from inventario.models import PoliticaFila

VERSAO_REGRAS = 'sauron.fila/2'
VERSOES_LIMIARES_COMPATIVEIS = {'sauron.fila/1', VERSAO_REGRAS}
PERMISSOES = ('inventario.view_ativo', 'inventario.view_vulnerabilidade',
              'inventario.view_incidencia', 'inventario.configurar_politica_fila')


def vigente():
    politica = PoliticaFila.objects.select_related('criado_por').first()
    if politica is None:
        return {'id': None, 'base': 'ambiente', 'limiar_epss': settings.SAURON_FILA_EPSS_LIMIAR,
                'limiar_cvss': settings.SAURON_FILA_CVSS_LIMIAR, 'regras_versao': VERSAO_REGRAS}
    if politica.regras_versao not in VERSOES_LIMIARES_COMPATIVEIS:
        raise ValidationError('A política registrada usa uma versão de regras não suportada.')
    politica.full_clean()
    return {'id': politica.pk, 'base': str(politica.pk), 'limiar_epss': politica.limiar_epss,
            'limiar_cvss': politica.limiar_cvss, 'regras_versao': VERSAO_REGRAS,
            'versao_limiares': politica.regras_versao}


@transaction.atomic
def publicar(usuario, limiar_epss, limiar_cvss, justificativa, base):
    travar_escrita()
    usuario = exigir(usuario, *PERMISSOES)
    ultima = PoliticaFila.objects.first()
    if base != (str(ultima.pk) if ultima else 'ambiente'):
        raise ValidationError('A política mudou durante o preenchimento; recarregue antes de salvar.')
    politica = PoliticaFila(limiar_epss=limiar_epss, limiar_cvss=limiar_cvss, justificativa=justificativa,
                           regras_versao=VERSAO_REGRAS, criado_por=usuario)
    politica.full_clean()
    with usar_usuario(usuario):
        politica.save()
        registrar_evento('CONFIGURAR_FILA', 'PoliticaFila', politica.pk,
                         {'base': base, 'regras_versao': VERSAO_REGRAS,
                          'limiar_epss': politica.limiar_epss, 'limiar_cvss': politica.limiar_cvss})
    return politica
