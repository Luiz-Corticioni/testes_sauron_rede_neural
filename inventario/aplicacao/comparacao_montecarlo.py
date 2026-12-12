"""Gravação de comparações recalculadas no servidor, sob autorização."""
from django.db import transaction

from inventario.aplicacao.autorizacao import exigir
from inventario.aplicacao.montecarlo import calcular_montecarlo, validar_parametros
from inventario.aplicacao.risco import versao_dados
from inventario.infraestrutura.auditoria import registrar_evento, travar_escrita, usar_usuario
from inventario.models import ComparacaoMonteCarlo

PERMISSOES = ('inventario.view_ativo', 'inventario.view_vulnerabilidade',
              'inventario.view_incidencia', 'inventario.view_dependencia', 'inventario.change_incidencia')


def guardar_comparacao(dados, usuario):
    usuario = exigir(usuario, *PERMISSOES)
    if not isinstance(dados, dict) or set(dados) != {'A', 'B', 'assinatura_base', 'versao_dados'}:
        raise ValueError('Informe duas alternativas e a identificação da base capturada.')
    parametros = [validar_parametros(dados[chave]) for chave in ('A', 'B')]
    campos_comuns = lambda p: {k: v for k, v in p.items() if k not in ('cves_corrigidas', 'incidencias_corrigidas')}
    if campos_comuns(parametros[0]) != campos_comuns(parametros[1]):
        raise ValueError('As alternativas não possuem os mesmos parâmetros de base.')
    resultados = [calcular_montecarlo(p) for p in parametros]
    a, b = resultados
    if (not a.get('disponivel') or not b.get('disponivel') or not a.get('quantidade_incidencias')
            or a.get('assinatura_base') != dados['assinatura_base']
            or b.get('assinatura_base') != dados['assinatura_base']
            or a.get('versao_dados') != dados['versao_dados']
            or b.get('versao_dados') != dados['versao_dados']
            or a.get('versao_modelo') != b.get('versao_modelo')
            or a.get('antes') != b.get('antes')
            or [p['perda'] for p in a['excedencia']] != [p['perda'] for p in b['excedencia']]):
        raise ValueError('A base mudou ou os resultados são incompatíveis; recalcule e capture as opções novamente.')
    campos = ('parametros', 'assinatura_base', 'versao_dados', 'versao_modelo', 'horizonte_dias',
              'n', 'seed', 'antes', 'depois', 'excedencia', 'quantidade_ativos', 'quantidade_incidencias')
    documento = {'formato': 'sauron.comparacao-montecarlo/1',
                 'alternativas': {chave: {k: resultado[k] for k in campos}
                                  for chave, resultado in zip(('A', 'B'), resultados)},
                 'aviso': ('Resultados hipotéticos recalculados pelo servidor; não comprovam perdas reais, '
                           'autenticidade do ambiente ou custos dos controles.')}
    with transaction.atomic():
        travar_escrita()
        usuario = exigir(usuario, *PERMISSOES)
        if versao_dados('puro') != dados['versao_dados']:
            raise ValueError('O inventário mudou durante a gravação; recalcule as opções.')
        with usar_usuario(usuario):
            registro = ComparacaoMonteCarlo.objects.create(documento=documento, criado_por=usuario)
            registrar_evento('GUARDAR_COMPARACAO', 'ComparacaoMonteCarlo', registro.pk)
    return registro
