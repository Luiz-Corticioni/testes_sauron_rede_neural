"""Operações humanas de investigação sem modificar a incidência vinculada."""
from django.core.exceptions import ValidationError
from django.db import transaction

from inventario.aplicacao.autorizacao import exigir
from inventario.infraestrutura.auditoria import registrar_evento, travar_escrita, usar_usuario
from inventario.models import Incidencia, Investigacao, RegistroInvestigacao

LEITURA = ('inventario.view_incidencia', 'inventario.view_ativo', 'inventario.view_vulnerabilidade',
           'inventario.view_investigacao', 'inventario.view_registroinvestigacao')
CRIAR = (*LEITURA, 'inventario.add_investigacao')
REGISTRAR = (*LEITURA, 'inventario.add_registroinvestigacao')


@transaction.atomic
def abrir(usuario, incidencia_id, titulo):
    travar_escrita()
    usuario = exigir(usuario, *CRIAR)
    incidencia = Incidencia.objects.get(pk=incidencia_id)
    titulo = titulo.strip()
    if not titulo:
        raise ValidationError('Informe o título da investigação.')
    investigacao = Investigacao(incidencia=incidencia, titulo=titulo, autor=usuario)
    investigacao.full_clean()
    with usar_usuario(usuario):
        investigacao.save()
        registrar_evento('ABRIR_INVESTIGACAO', 'Investigacao', investigacao.pk,
                         {'incidencia_id': incidencia.pk})
    return investigacao


@transaction.atomic
def registrar(usuario, investigacao_id, tipo, descricao):
    travar_escrita()
    usuario = exigir(usuario, *REGISTRAR)
    investigacao = Investigacao.objects.get(pk=investigacao_id)
    descricao = descricao.strip()
    if not descricao:
        raise ValidationError('Informe o conteúdo do registro.')
    registro = RegistroInvestigacao(investigacao=investigacao, tipo=tipo, descricao=descricao, autor=usuario)
    registro.full_clean()
    with usar_usuario(usuario):
        registro.save()
        registrar_evento('REGISTRAR_INVESTIGACAO', 'RegistroInvestigacao', registro.pk,
                         {'investigacao_id': investigacao.pk, 'tipo': tipo})
    return registro
