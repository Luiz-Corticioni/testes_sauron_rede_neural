"""Reconstitui fotografia em SQLite temporário e executa a consulta real da fila."""
import argparse
from contextlib import ExitStack
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inventario.dominio.observacoes import numero_json_finito, pares_unicos, rejeitar_constante  # noqa: E402
from inventario.dominio.snapshot_fila import validar  # noqa: E402
from inventario.infraestrutura.ambiente_descartavel import configurar  # noqa: E402


def identificar_ambiente():
    """Versões declaradas por metadados locais, sem autenticar o ambiente."""
    from importlib.metadata import PackageNotFoundError, version
    import sqlite3

    pacotes = {}
    for nome in ('Django', 'asgiref', 'sqlparse', 'tzdata'):
        try:
            valor = version(nome)
            if not isinstance(valor, str) or not 0 < len(valor) <= 200:
                raise ValueError('Metadado de versão inválido.')
            pacotes[nome] = {'estado': 'observado', 'versao': valor}
        except PackageNotFoundError:
            pacotes[nome] = {'estado': 'nao_instalado', 'versao': None}
        except (OSError, ValueError, TypeError):
            pacotes[nome] = {'estado': 'indisponivel', 'versao': None}
    return {'sqlite_versao': sqlite3.sqlite_version, 'python_implementacao': sys.implementation.name,
            'pacotes': pacotes}


def executar(dados, orcamento, seed):
    corte, fuso, atingidas = validar(dados, orcamento, seed)
    codigos = ('scripts/backtest_fila_atual.py', 'inventario/dominio/snapshot_fila.py',
               'inventario/dominio/observacoes.py',
               'inventario/aplicacao/fila_decisoes.py', 'inventario/aplicacao/epss.py',
               'inventario/infraestrutura/ambiente_descartavel.py', 'requirements.txt',
               'sauron_web/settings.py', 'inventario/models/incidencias.py',
               'inventario/models/ativos.py', 'inventario/models/vulnerabilidades.py')
    raiz = Path(__file__).resolve().parents[1]
    antes = {nome: hashlib.sha256((raiz / nome).read_bytes()).hexdigest() for nome in codigos}
    with TemporaryDirectory(prefix='alethion-backtest-fila-') as pasta, ExitStack() as recursos:
        configurar(pasta)
        import django
        django.setup()
        from django.core.management import call_command
        from django.contrib.auth import get_user_model
        from django.db import connection
        from inventario.aplicacao.fila_decisoes import consultar_fila
        from inventario.models import Ativo, Incidencia, ObservacaoEPSS, Sala, Vulnerabilidade

        esperado = str(Path(pasta) / 'descartavel.sqlite3')
        if connection.vendor != 'sqlite' or str(connection.settings_dict['NAME']) != esperado:
            raise RuntimeError('Banco temporário não foi isolado; execução recusada.')
        recursos.callback(connection.close)
        call_command('migrate', verbosity=0, interactive=False)
        sala = Sala.objects.create(id='BACKTEST', nome='Recorte offline')
        ator = get_user_model().objects.create_user('ator-temporario-backtest') if any(
            item['status'] == 'ACEITA' for item in dados['incidencias']) else None
        ativos, vulnerabilidades = {}, {}
        for item in dados['incidencias']:
            if item['ativo'] not in ativos:
                numero = len(ativos) + 1
                ativo = Ativo(id=f'1A{numero:05}', id_numerico=numero, tipo='1', nome='Ativo histórico',
                              hostname=f'backtest-{numero}', fabricante='Não informado', sala=sala,
                              exposto_internet=item['exposto'])
                Ativo.objects.bulk_create([ativo])
                ativos[item['ativo']] = ativo
            if item['cve'] not in vulnerabilidades:
                numero = len(vulnerabilidades) + 1
                epss = item['epss']
                observacao = None
                if epss and epss['observacao_coerente']:
                    observacao = ObservacaoEPSS.objects.create(cve_id=item['cve'], data=epss['data'],
                        epss=epss['valor'], percentil=0, assinatura=hashlib.sha256(item['cve'].encode()).hexdigest())
                vul = Vulnerabilidade(id=f'VUL-BACK-{numero:05}', cve_id=item['cve'], descricao='Fotografia histórica',
                    categoria='OUTRA', cvss=item['cvss'], kev=item['kev'], epss=epss['valor'] if epss else None,
                    epss_data=epss['data'] if epss else None, epss_observacao=observacao)
                Vulnerabilidade.objects.bulk_create([vul])
                vulnerabilidades[item['cve']] = vul
            Incidencia.objects.bulk_create([Incidencia(id=item['id'], ativo=ativos[item['ativo']],
                vulnerabilidade=vulnerabilidades[item['cve']], status=item['status'], detectada_em=item['detectada_em'],
                prazo_correcao=item['prazo'], decisao_pendente=item['decisao_pendente'],
                aceita_por=ator if item['status'] == 'ACEITA' else None,
                aceita_ate=item.get('aceite_ate'), justificativa=item.get('aceite_justificativa', ''))])
        with patch('inventario.aplicacao.fila_decisoes.timezone.now', return_value=corte), \
                patch('inventario.aplicacao.fila_decisoes.timezone.localdate', return_value=corte.astimezone(fuso).date()):
            fila = list(consultar_fila(dados['politica']).values_list('pk', 'ordem_fila'))
        elegiveis = {pk for pk, _ in fila}
        linhas = [item for item in dados['incidencias'] if item['id'] in elegiveis]
        if orcamento > len(linhas):
            raise ValueError('Orçamento excede o número de incidências elegíveis.')
        cvss = sorted(linhas, key=lambda x: (-x['cvss'], x['id']))
        epss = sorted(linhas, key=lambda x: (x['epss'] is None or not x['epss']['observacao_coerente'],
            -(x['epss']['valor'] if x['epss'] and x['epss']['observacao_coerente'] else 0), x['id']))
        aleatoria = sorted(elegiveis)
        random.Random(seed).shuffle(aleatoria)
        estrategias = {'fila_atual': [pk for pk, _ in fila], 'cvss': [x['id'] for x in cvss],
                       'epss': [x['id'] for x in epss], 'aleatoria': aleatoria}
        eventos_elegiveis = atingidas & elegiveis
        epss_ausentes = sum(item['epss'] is None for item in linhas)
        epss_incoerentes = sum(item['epss'] is not None and not item['epss']['observacao_coerente'] for item in linhas)
        epss_antigos = sum(item['epss'] is not None and item['epss']['observacao_coerente']
            and item['epss']['data'] < (corte.date() - timedelta(days=2)).isoformat() for item in linhas)
        sem_epss_comparavel = {item['id'] for item in linhas
                               if item['epss'] is None or not item['epss']['observacao_coerente']}
        resultado = {}
        for nome, ordem in estrategias.items():
            selecionados = ordem[:orcamento]
            acertos = len(set(selecionados) & eventos_elegiveis)
            resultado[nome] = {'selecionadas': selecionados, 'eventos_selecionados': acertos,
                'cobertura': acertos / len(eventos_elegiveis) if eventos_elegiveis else None,
                'fracao_selecionada_com_evento': acertos / len(selecionados),
                'selecionadas_sem_epss_comparavel': len(set(selecionados) & sem_epss_comparavel)}
        depois = {nome: hashlib.sha256((raiz / nome).read_bytes()).hexdigest() for nome in codigos}
        return {'formato': 'alethion.resultado-backtest-fila/1', 'fonte_declarada': dados['fonte'],
            'corte': dados['corte'], 'fim': dados['fim'], 'fuso_local': dados['fuso_local'],
            'snapshot_observado_em': dados['snapshot_observado_em'],
            'snapshot_disponivel_em': dados['snapshot_disponivel_em'],
            'cobertura_eventos_ate': dados['cobertura_eventos_ate'],
            'eventos_extraidos_em': dados['eventos_extraidos_em'],
            'politica_declarada': dados['politica'], 'orcamento': orcamento, 'seed': seed,
            'elegiveis': len(elegiveis), 'excluidas_corrigidas': len(dados['incidencias']) - len(elegiveis),
            'eventos_elegiveis': len(eventos_elegiveis), 'eventos_fora_da_fila': len(atingidas - elegiveis),
            'qualidade_epss': {'ausentes': epss_ausentes, 'incoerentes': epss_incoerentes,
                              'coerentes_antigos': epss_antigos},
            'ordem_fila': [{'incidencia': pk, 'regra': regra} for pk, regra in fila], 'estrategias': resultado,
            'python': sys.version.split()[0], 'django': django.get_version(), 'banco': 'sqlite_temporario',
            'ambiente_execucao': identificar_ambiente(),
            'codigo_em_disco_antes': antes, 'codigo_em_disco_depois': depois,
            'estado_codigo_em_disco': 'sem_alteracao_detectada' if antes == depois else 'alteracao_detectada',
            'aviso': 'Fotografia e eventos declarados; não comprovam exploração, causalidade ou representatividade.'}


def main():
    parser = argparse.ArgumentParser(description='Backtest offline da fila atual em banco SQLite descartável.')
    parser.add_argument('entrada')
    parser.add_argument('--orcamento', type=int, required=True)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--saida')
    args = parser.parse_args()
    try:
        with Path(args.entrada).open('rb') as arquivo:
            bruto = arquivo.read(5 * 1024 * 1024 + 1)
        if len(bruto) > 5 * 1024 * 1024:
            raise ValueError('Entrada excede 5 MiB.')
        dados = json.loads(bruto.decode('utf-8-sig'), object_pairs_hook=pares_unicos,
                           parse_constant=rejeitar_constante, parse_float=numero_json_finito)
        resultado = executar(dados, args.orcamento, args.seed)
        resultado['entrada_sha256'] = hashlib.sha256(bruto).hexdigest()
        texto = json.dumps(resultado, ensure_ascii=True, indent=2, allow_nan=False) + '\n'
        if args.saida:
            with Path(args.saida).open('x', encoding='utf-8') as arquivo:
                arquivo.write(texto)
        else:
            print(texto)
    except (OSError, ValueError, TypeError, RecursionError, RuntimeError) as erro:
        parser.error(str(erro))


if __name__ == '__main__':
    main()
