"""Cadastro e simulação de cenário de perda com autorização explícita."""
from copy import copy
from decimal import Decimal
from django.db import transaction

from inventario.aplicacao.autorizacao import exigir
from inventario.infraestrutura.auditoria import registrar_evento, travar_escrita, usar_usuario
from inventario.infraestrutura.limite_simulacoes import vaga_simulacao
from inventario.matematica.cenario_financeiro import simular_interrupcao
from inventario.matematica.montecarlo import numero


@transaction.atomic
def criar_cenario(cenario, usuario):
    travar_escrita()
    usuario = exigir(usuario, "inventario.view_ativo", "inventario.view_cenariofinanceiro", "inventario.add_cenariofinanceiro")
    cenario.criado_por = usuario
    cenario.full_clean()
    with usar_usuario(usuario):
        cenario.save()
        registrar_evento("CRIAR", "CenarioFinanceiro", cenario.pk, {"ativo": cenario.ativo_id})
    return cenario


def calcular_cenario(cenario, usuario, n=20000, seed=42, limite=None, secundaria=None):
    exigir(usuario, "inventario.view_ativo", "inventario.view_cenariofinanceiro")
    cenario.full_clean()
    with vaga_simulacao():
        resultado = simular_interrupcao(cenario, n=n, seed=seed, limite=limite, secundaria=secundaria)
    from inventario.aplicacao.qualidade_dados import qualidade_premissas
    qualidade = qualidade_premissas(cenario)
    if secundaria is not None:
        from inventario.dominio.qualidade_dados import avaliar, componente
        qualidade = avaliar(qualidade["componentes"] + [componente(
            "origem_secundaria", "Origem da perda secundária", None, None,
            "Parâmetros da simulação", motivo="A origem não é recebida por este serviço; validação indisponível.")])
    resultado["qualidade_dados"] = qualidade
    return resultado


def calcular_compartilhado(cenario, usuario, escopo, impactos, sem_sobreposicao, n=20000, seed=42, limite=None):
    """Causa comum; chances condicionais são premissas informadas, não estimativas do grafo."""
    from inventario.aplicacao.relacoes import analisar_relacoes
    exigir(usuario, "inventario.view_ativo", "inventario.view_cenariofinanceiro", "inventario.view_relacaoativos")
    cenario.full_clean()
    if sem_sobreposicao is not True:
        raise ValueError("Confirme que os custos são incrementais e não se sobrepõem.")
    if not isinstance(impactos, list) or not 1 <= len(impactos) <= 10:
        raise ValueError("Informe de um a dez serviços dependentes.")
    grafo = analisar_relacoes(usuario, tipo="NEGOCIO", escopo=escopo, origem=cenario.ativo_id, limite=100)
    if grafo["limitado"]:
        raise ValueError("O recorte ultrapassa 100 serviços; restrinja o perímetro antes de simular.")
    permitidos = {item["id"] for item in grafo["itens"]}
    vistos, custos, adicionais = set(), Decimal(cenario.custo_hora), Decimal(cenario.custo_adicional)
    for item in impactos:
        obrigatorios = {"ativo_id", "custo_hora", "custo_adicional", "justificativa"}
        if not isinstance(item, dict) or not obrigatorios <= set(item) or set(item) - obrigatorios - {"probabilidade_condicional"}:
            raise ValueError("Informe ativo, custos e justificativa de cada serviço.")
        identificador = item["ativo_id"]
        justificativa = item["justificativa"]
        if not isinstance(identificador, str) or identificador not in permitidos or identificador in vistos:
            raise ValueError("Serviço repetido ou fora do alcance elegível no escopo informado.")
        if not isinstance(justificativa, str) or not justificativa.strip() or len(justificativa) > 300:
            raise ValueError("Informe a origem ou justificativa de cada custo, com até 300 caracteres.")
        probabilidade = item.get("probabilidade_condicional", 1)
        if isinstance(probabilidade, bool) or not isinstance(probabilidade, (int, float, Decimal)):
            raise ValueError("A chance condicional deve ser um número entre 0 e 1.")
        numero(float(probabilidade), "Chance condicional", 0, 1)
        for chave, teto in (("custo_hora", 1000000000), ("custo_adicional", 1000000000000)):
            valor = item[chave]
            if isinstance(valor, bool) or not isinstance(valor, (int, float, Decimal)):
                raise ValueError("Custos devem ser números não negativos.")
            numero(float(valor), chave, 0, teto)
        vistos.add(identificador)
        custos += Decimal(str(item["custo_hora"]))
        adicionais += Decimal(str(item["custo_adicional"]))
    if custos > 1000000000 or adicionais > 1000000000000:
        raise ValueError("A soma dos custos supera o limite permitido para a simulação.")
    combinado = copy(cenario)
    combinado.custo_hora, combinado.custo_adicional = custos, adicionais
    selecionados = [{**item, "probabilidade_condicional": item.get("probabilidade_condicional", 1)} for item in impactos]
    with vaga_simulacao():
        if all(float(item["probabilidade_condicional"]) == 1 for item in selecionados):
            resultado = simular_interrupcao(combinado, n=n, seed=seed, limite=limite)
            resultado["versao_modelo"] = "sauron.interrupcao-compartilhada/30d-v1"
        else:
            from inventario.matematica.cenario_financeiro import simular_afetacao_condicional
            resultado = simular_afetacao_condicional(cenario, selecionados, n=n, seed=seed, limite=limite)
    resultado.update(escopo=grafo["escopo"],
                     snapshot_sha256=grafo["snapshot_sha256"], relacoes_excluidas=grafo["excluidas"],
                     custos_servicos=selecionados, custo_total_hora=float(custos), custo_total_adicional=float(adicionais))
    from inventario.aplicacao.qualidade_dados import qualidade_premissas
    from inventario.dominio.qualidade_dados import avaliar, componente
    qualidade = qualidade_premissas(cenario)
    justificativas = componente("impactos", "Justificativas declaradas dos impactos", len(selecionados), len(selecionados),
        "Declarações dos impactos selecionados", motivo="A existência do texto não verifica a evidência ou a ausência de sobreposição.")
    resultado["qualidade_dados"] = avaliar(qualidade["componentes"] + [justificativas])
    return resultado


def validar_faixas_sensibilidade(cenario, faixas):
    limites = {"probabilidade": 1, "custo_hora": 1000000000, "custo_adicional": 1000000000000}
    if not isinstance(faixas, dict) or not faixas or set(faixas) - set(limites):
        raise ValueError("Informe ao menos uma faixa conhecida.")
    verificadas = {}
    for campo, faixa in faixas.items():
        if not isinstance(faixa, (list, tuple)) or len(faixa) != 2:
            raise ValueError("Cada faixa exige mínimo e máximo.")
        valores = []
        for valor in faixa:
            if isinstance(valor, bool) or not isinstance(valor, (int, float, Decimal)):
                raise ValueError("Faixas devem conter números finitos.")
            valores.append(numero(float(valor), campo, 0, limites[campo]))
        if not valores[0] <= float(getattr(cenario, campo)) <= valores[1]:
            raise ValueError("Cada faixa deve incluir o valor original do cenário.")
        verificadas[campo] = valores
    return verificadas


def analisar_sensibilidade_global(cenario, usuario, faixas):
    """Índices para incerteza conjunta, apenas sob as distribuições declaradas."""
    from inventario.matematica.sensibilidade_global import decompor_media
    exigir(usuario, "inventario.view_ativo", "inventario.view_cenariofinanceiro")
    cenario.full_clean()
    verificadas = validar_faixas_sensibilidade(cenario, faixas)
    fontes_antes = identificar_fontes_global()
    funcoes_antes = identificar_funcoes_global()
    ambiente_antes = identificar_ambiente_calculo()
    resultado = decompor_media(cenario, verificadas)
    ambiente_depois = identificar_ambiente_calculo()
    funcoes_depois = identificar_funcoes_global()
    fontes_depois = identificar_fontes_global()
    estado = ('indisponivel' if not fontes_antes['completo'] or not fontes_depois['completo']
              else 'sem_alteracao_detectada' if fontes_antes['arquivos_sha256'] == fontes_depois['arquivos_sha256']
              else 'alteracao_detectada')
    estado_funcoes = ('indisponivel' if not all(funcoes_antes.values()) or not all(funcoes_depois.values())
                      else 'sem_alteracao_detectada' if funcoes_antes == funcoes_depois else 'alteracao_detectada')
    from inventario.aplicacao.qualidade_dados import qualidade_premissas
    from inventario.dominio.qualidade_dados import avaliar, componente
    qualidade = qualidade_premissas(cenario)
    origem_faixas = componente('faixas', 'Origem das faixas de sensibilidade', None, None,
        'Faixas da análise', motivo='O serviço não recebe nem verifica a origem informada na interface.')
    resultado.update(faixas=verificadas, versao_modelo='sauron.sobol-media-interrupcao/1',
                     fontes_antes_sha256=fontes_antes['arquivos_sha256'],
                     fontes_depois_sha256=fontes_depois['arquivos_sha256'], estado_fontes=estado,
                     funcoes_antes_sha256=funcoes_antes, funcoes_depois_sha256=funcoes_depois,
                     estado_funcoes=estado_funcoes, versao_identificacao_funcoes='bytecode-canonico/1',
                     ambiente_calculo_antes=ambiente_antes, ambiente_calculo_depois=ambiente_depois,
                     qualidade_dados=avaliar(qualidade['componentes'] + [origem_faixas]))
    return resultado


def analisar_sensibilidade(cenario, usuario, faixas, n=10000, seed=42):
    """Varia uma premissa por vez com faixas informadas e sorteios comuns."""
    exigir(usuario, "inventario.view_ativo", "inventario.view_cenariofinanceiro")
    cenario.full_clean()
    if type(n) is not int or not 100 <= n <= 20000:
        raise ValueError("A sensibilidade aceita de 100 a 20000 simulações.")
    verificadas = validar_faixas_sensibilidade(cenario, faixas)
    with vaga_simulacao():
        fontes_antes = identificar_fontes_sensibilidade()
        funcoes_antes = identificar_funcoes_sensibilidade()
        simulacao_base = simular_interrupcao(cenario, n=n, seed=seed)
        base = simulacao_base["atual"]["media"]
        resultados = []
        for campo, (baixo, alto) in verificadas.items():
            medias = []
            for valor in (baixo, alto):
                variante = copy(cenario)
                setattr(variante, campo, valor)
                medias.append(simular_interrupcao(variante, n=n, seed=seed)["atual"]["media"])
            resultados.append({"campo": campo, "minimo": baixo, "maximo": alto,
                               "media_min": medias[0], "media_max": medias[1]})
        fontes_depois = identificar_fontes_sensibilidade()
        funcoes_depois = identificar_funcoes_sensibilidade()
    from inventario.aplicacao.qualidade_dados import qualidade_premissas
    from inventario.dominio.qualidade_dados import avaliar, componente
    qualidade = qualidade_premissas(cenario)
    origem_faixas = componente("faixas", "Origem das faixas de sensibilidade", None, None,
        "Faixas da análise", motivo="O serviço não recebe nem verifica a origem informada na interface.")
    return {"versao_modelo": "sauron.sensibilidade/30d-v1", "n": n, "seed": seed,
            "modelo_base": simulacao_base["versao_modelo"], "media_base": base, "faixas": resultados,
            "qualidade_dados": avaliar(qualidade["componentes"] + [origem_faixas]),
            "rastreabilidade_calculo": rastreabilidade_sensibilidade(
                fontes_antes, fontes_depois, funcoes_antes, funcoes_depois)}


def identificar_fontes_sensibilidade():
    """Identifica arquivos em disco, sem afirmar que correspondem ao código carregado."""
    from hashlib import sha256
    from pathlib import Path
    from django.conf import settings

    caminhos = ('inventario/aplicacao/cenario_financeiro.py',
                'inventario/matematica/cenario_financeiro.py',
                'inventario/matematica/montecarlo.py')
    hashes = {}
    for caminho in caminhos:
        try:
            hashes[caminho] = sha256((Path(settings.BASE_DIR) / caminho).read_bytes()).hexdigest()
        except OSError:
            hashes[caminho] = None
    return {'arquivos_sha256': hashes, 'completo': all(hashes.values()),
            'limite': 'Arquivos em disco no momento da leitura; não provam o código carregado nem identificam todas as dependências.'}


def identificar_fontes_global():
    """Lê apenas arquivos relevantes à análise global no momento da consulta."""
    from hashlib import sha256
    from pathlib import Path
    from django.conf import settings

    caminhos = ('inventario/aplicacao/cenario_financeiro.py', 'inventario/matematica/sensibilidade_global.py',
                'inventario/matematica/cenario_financeiro.py', 'inventario/matematica/montecarlo.py')
    hashes = {}
    for caminho in caminhos:
        try:
            hashes[caminho] = sha256((Path(settings.BASE_DIR) / caminho).read_bytes()).hexdigest()
        except OSError:
            hashes[caminho] = None
    return {'arquivos_sha256': hashes, 'completo': all(hashes.values())}


def _normalizar_codigo(valor):
    """Representação estável de partes de um objeto de código Python."""
    import json
    import types

    if isinstance(valor, types.CodeType):
        return {'bytecode': valor.co_code.hex(), 'constantes': [_normalizar_codigo(c) for c in valor.co_consts],
                'nomes': valor.co_names, 'variaveis': valor.co_varnames,
                'livres': valor.co_freevars, 'celulas': valor.co_cellvars,
                'argumentos': [valor.co_argcount, valor.co_posonlyargcount, valor.co_kwonlyargcount],
                'flags': valor.co_flags, 'excecoes': valor.co_exceptiontable.hex()}
    if valor is None or type(valor) in (str, int, bool):
        return [type(valor).__name__, valor]
    if type(valor) is float:
        return ['float', valor.hex()]
    if type(valor) is complex:
        return ['complex', valor.real.hex(), valor.imag.hex()]
    if type(valor) is bytes:
        return ['bytes', valor.hex()]
    if type(valor) in (tuple, frozenset):
        itens = [_normalizar_codigo(v) for v in valor]
        if type(valor) is frozenset:
            itens.sort(key=lambda v: json.dumps(v, sort_keys=True, ensure_ascii=True))
        return [type(valor).__name__, itens]
    if valor is Ellipsis:
        return ['ellipsis']
    raise ValueError('Constante de código não suportada.')


def _identificar_funcoes(funcoes):
    """Calcula hashes de código selecionado; não autentica funções ou ambiente."""
    import hashlib
    import json
    hashes = {}
    for nome, funcao in funcoes.items():
        codigo = getattr(funcao, '__code__', None)
        try:
            canonico = json.dumps(_normalizar_codigo(codigo), sort_keys=True, ensure_ascii=True, separators=(',', ':'))
            hashes[nome] = hashlib.sha256(canonico.encode('ascii')).hexdigest() if codigo is not None else None
        except (TypeError, ValueError):
            hashes[nome] = None
    return hashes


def identificar_funcoes_sensibilidade():
    """Identifica objetos de código selecionados da análise individual."""
    simulador = simular_interrupcao
    globais = getattr(simulador, '__globals__', {})
    pert = globais.get('pert')
    auxiliares = getattr(pert, '__globals__', {})
    funcoes = {'analisar_sensibilidade': analisar_sensibilidade, 'simular_interrupcao': simulador,
               'validar_faixas_sensibilidade': validar_faixas_sensibilidade,
               'numero': globais.get('numero'), 'pert': pert, 'resumo': globais.get('resumo'),
               'curva_excedencia': globais.get('curva_excedencia'),
               'validar_custos': auxiliares.get('validar_custos')}
    return _identificar_funcoes(funcoes)


def identificar_funcoes_global():
    """Identifica apenas as funções Python principais da análise conjunta."""
    from inventario.matematica.sensibilidade_global import decompor_media
    return _identificar_funcoes({'analisar_sensibilidade_global': analisar_sensibilidade_global,
                                'validar_faixas_sensibilidade': validar_faixas_sensibilidade,
                                'decompor_media': decompor_media})


def identificar_ambiente_calculo():
    """Observa versões e arquitetura do processo, sem autenticar o ambiente."""
    import platform
    import sys
    import django
    import numpy

    return {'python': '.'.join(str(v) for v in sys.version_info[:3]),
            'implementacao_python': platform.python_implementation(),
            'arquitetura': platform.machine() or None,
            'django': django.get_version(), 'numpy': numpy.__version__}


def rastreabilidade_sensibilidade(antes, depois, funcoes_antes, funcoes_depois):
    """Registra observações locais sem presumir identidade do código carregado."""
    ambiente = identificar_ambiente_calculo()
    if not antes['completo'] or not depois['completo']:
        estado = 'indisponivel'
    elif antes['arquivos_sha256'] == depois['arquivos_sha256']:
        estado = 'sem_alteracao_detectada'
    else:
        estado = 'alteracao_detectada'
    return {
        **ambiente,
        'arquivos_antes': antes['arquivos_sha256'],
        'arquivos_depois': depois['arquivos_sha256'],
        'estado_arquivos': estado,
        'funcoes_antes_sha256': funcoes_antes,
        'funcoes_depois_sha256': funcoes_depois,
        'versao_identificacao_funcoes': 'bytecode-canonico/1',
        'estado_funcoes': ('indisponivel' if not all(funcoes_antes.values()) or not all(funcoes_depois.values())
                           else 'sem_alteracao_detectada' if funcoes_antes == funcoes_depois else 'alteracao_detectada'),
        'limite': ('Arquivos em disco não identificam o código carregado. Os hashes de funções cobrem apenas '
                   'objetos de código selecionados, dependem do Python e de metadados de compilação e não '
                   'autenticam o ambiente nem identificam toda a imagem, estado ou dependências.'),
    }


def comparar_rastreabilidade_sensibilidade(documento):
    """Compara um registro com observações atuais, sem autenticar o documento."""
    if not isinstance(documento, dict) or documento.get('formato') != 'sauron.sensibilidade-exportacao/1':
        raise ValueError('Formato de exportação não reconhecido.')
    resultado = documento.get('resultado')
    if documento.get('tipo_analise') not in (None, 'individual', 'global'):
        raise ValueError('Tipo de análise não reconhecido.')
    if documento.get('tipo_analise') == 'global':
        import sys
        import numpy
        if not isinstance(resultado, dict) or resultado.get('versao_modelo') != 'sauron.sobol-media-interrupcao/1':
            raise ValueError('Modelo de análise conjunta não reconhecido.')
        ambiente = documento.get('ambiente')
        if not isinstance(ambiente, dict):
            raise ValueError('Identificação do ambiente ausente.')
        fontes = identificar_fontes_global()
        funcoes = identificar_funcoes_global()
        ambiente_atual = identificar_ambiente_calculo()
        ambiente_antes = resultado.get('ambiente_calculo_antes')
        ambiente_depois = resultado.get('ambiente_calculo_depois')
        antes, depois = resultado.get('fontes_antes_sha256'), resultado.get('fontes_depois_sha256')
        funcoes_antes = resultado.get('funcoes_antes_sha256')
        funcoes_depois = resultado.get('funcoes_depois_sha256')
        return {'python': ambiente.get('python') == '.'.join(str(v) for v in sys.version_info[:3]),
                'numpy': ambiente.get('numpy') == numpy.__version__,
                'ambiente_calculo': (all(ambiente_atual.values()) and isinstance(ambiente_antes, dict)
                                     and ambiente_antes == ambiente_depois == ambiente_atual),
                'arquivos': (resultado.get('estado_fontes') == 'sem_alteracao_detectada' and fontes['completo']
                             and isinstance(antes, dict) and antes == depois == fontes['arquivos_sha256']),
                'funcoes': (resultado.get('versao_identificacao_funcoes') == 'bytecode-canonico/1'
                            and resultado.get('estado_funcoes') == 'sem_alteracao_detectada'
                            and all(funcoes.values()) and isinstance(funcoes_antes, dict)
                            and funcoes_antes == funcoes_depois == funcoes)}
    if (not isinstance(resultado, dict) or resultado.get('versao_modelo') != 'sauron.sensibilidade/30d-v1'
            or resultado.get('modelo_base') != 'sauron.interrupcao/30d-v2'
            or type(resultado.get('n')) is not int or not 100 <= resultado['n'] <= 20000
            or type(resultado.get('seed')) is not int or not 0 <= resultado['seed'] < 2**32):
        raise ValueError('Modelo ou parâmetros de análise individual não reconhecidos.')
    r = resultado.get('rastreabilidade_calculo')
    if not isinstance(r, dict) or r.get('versao_identificacao_funcoes') != 'bytecode-canonico/1':
        raise ValueError('Registro sem identificação de funções compatível; não invente dados para análises antigas.')
    fontes = identificar_fontes_sensibilidade()
    funcoes = identificar_funcoes_sensibilidade()
    atual = rastreabilidade_sensibilidade(fontes, fontes, funcoes, funcoes)
    verificacoes = {}
    for campo in ('python', 'implementacao_python', 'arquitetura', 'django', 'numpy'):
        verificacoes[campo] = bool(r.get(campo)) and r.get(campo) == atual[campo]
    for nome, chave in (('arquivos', 'arquivos'), ('funcoes', 'funcoes')):
        sufixo = '_sha256' if nome == 'funcoes' else ''
        antes, depois = r.get(f'{chave}_antes{sufixo}'), r.get(f'{chave}_depois{sufixo}')
        chave_atual = 'arquivos_antes' if nome == 'arquivos' else 'funcoes_antes_sha256'
        esperado = atual[chave_atual]
        verificacoes[nome] = (r.get(f'estado_{nome}') == 'sem_alteracao_detectada'
                              and atual[f'estado_{nome}'] == 'sem_alteracao_detectada'
                              and isinstance(antes, dict) and antes == depois == esperado)
    return verificacoes


def exportacao_sensibilidade(cenario, resultado, origem):
    """Registra as entradas usadas, sem afirmar validação da origem declarada."""
    import sys
    import numpy
    from django.utils import timezone
    from inventario.infraestrutura.identidade_implantacao import identidade_implantacao

    campos = ("nome", "ativo_id", "descricao", "probabilidade", "probabilidade_apos", "controle",
              "horas_min", "horas_moda", "horas_max", "custo_hora", "custo_adicional",
              "funcionarios_afetados", "contas_privilegiadas", "origem", "qualidade", "data_referencia", "proveniencia_premissas")
    return {
        "formato": "sauron.sensibilidade-exportacao/1",
        "tipo_analise": "global" if resultado.get('versao_modelo') == 'sauron.sobol-media-interrupcao/1' else "individual",
        "criado_em": timezone.now(),
        "cenario_id": cenario.pk,
        "premissas": {campo: getattr(cenario, campo) for campo in campos},
        "origem_faixas_declarada": origem,
        "resultado": resultado,
        "ambiente": {"python": '.'.join(str(v) for v in sys.version_info[:3]), "numpy": numpy.__version__,
                     "codigo_em_disco": identificar_fontes_sensibilidade(),
                     "implantacao_observada": identidade_implantacao()},
        "aviso": "Resultados hipotéticos para 30 dias; a origem é declarada e não foi verificada. O arquivo não é assinado nem comprova integridade.",
    }


def guardar_sensibilidade(cenario, resultado, origem, usuario):
    import json
    from django.core.serializers.json import DjangoJSONEncoder
    from inventario.models import CenarioFinanceiro, ExecucaoSensibilidade

    exigir(usuario, "inventario.view_ativo", "inventario.view_cenariofinanceiro", "inventario.add_cenariofinanceiro")
    documento = exportacao_sensibilidade(cenario, resultado, origem)
    with transaction.atomic():
        travar_escrita()
        usuario = exigir(usuario, "inventario.view_ativo", "inventario.view_cenariofinanceiro", "inventario.add_cenariofinanceiro")
        atual = CenarioFinanceiro.objects.select_for_update().get(pk=cenario.pk)
        if exportacao_sensibilidade(atual, resultado, origem)["premissas"] != documento["premissas"]:
            raise ValueError("O cenário mudou durante a análise; execute novamente.")
        dados = json.loads(json.dumps(documento, cls=DjangoJSONEncoder, allow_nan=False))
        with usar_usuario(usuario):
            execucao = ExecucaoSensibilidade.objects.create(cenario=atual, documento=dados, criado_por=usuario)
            registrar_evento("SIMULAR_SENSIBILIDADE", "CenarioFinanceiro", atual.pk,
                             {"execucao": execucao.pk, "tipo": dados['tipo_analise']})
    return execucao
