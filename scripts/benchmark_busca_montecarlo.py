"""Mede busca paginada com dados sintéticos; nunca usa o banco normal da aplicação.

SQLite temporário: python scripts/benchmark_busca_montecarlo.py --quantidade 10000
PostgreSQL: informe SAURON_BENCHMARK_POSTGRES_URL para um banco vazio chamado
alethion_benchmark_descartavel e passe --postgres-descartavel.
"""
import argparse
import json
import os
from pathlib import Path
import statistics
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import urlsplit

parser = argparse.ArgumentParser()
parser.add_argument('--quantidade', type=int, choices=(10000, 50000), default=10000)
parser.add_argument('--postgres-descartavel', action='store_true')
opcoes = parser.parse_args()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inventario.infraestrutura.ambiente_descartavel import configurar  # noqa: E402

with TemporaryDirectory(prefix='alethion-busca-benchmark-') as pasta:
    url_benchmark = os.environ.get('SAURON_BENCHMARK_POSTGRES_URL', '')
    configurar(pasta)
    if opcoes.postgres_descartavel:
        url = url_benchmark
        partes = urlsplit(url)
        if partes.scheme not in ('postgres', 'postgresql') or partes.path != '/alethion_benchmark_descartavel':
            raise SystemExit('Informe SAURON_BENCHMARK_POSTGRES_URL com banco descartável de nome exato alethion_benchmark_descartavel.')
        os.environ['DATABASE_URL'] = url
    import django
    django.setup()
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.db import connection
    from django.test import Client
    from django.utils import timezone
    from django_otp.plugins.otp_totp.models import TOTPDevice
    from inventario.models import Ativo, Incidencia, Sala, Vulnerabilidade

    nome_esperado = 'alethion_benchmark_descartavel' if opcoes.postgres_descartavel else str(Path(pasta) / 'descartavel.sqlite3')
    fornecedor = 'postgresql' if opcoes.postgres_descartavel else 'sqlite'
    if connection.vendor != fornecedor or str(connection.settings_dict['NAME']) != nome_esperado:
        raise SystemExit('Banco de benchmark não está isolado; execução recusada.')
    if connection.introspection.table_names():
        raise SystemExit('Banco não está vazio; benchmark recusado sem modificar dados.')
    call_command('migrate', verbosity=0, interactive=False)
    usuario = get_user_model().objects.create_superuser('benchmark', 'benchmark@example.invalid', 'Senha-ficticia-123!')
    dispositivo = TOTPDevice.objects.create(user=usuario, name='Teste', confirmed=True)
    sala = Sala.objects.create(id='BENCH', nome='Sala fictícia')
    vulnerabilidade = Vulnerabilidade.objects.create(id='VUL-BENCH', descricao='Fictícia', categoria='RCE', cvss=5.3)
    for inicio in range(1, opcoes.quantidade + 1, 1000):
        numeros = range(inicio, min(inicio + 1000, opcoes.quantidade + 1))
        Ativo.objects.bulk_create([Ativo(id=f'1A{i:05}', id_numerico=i, tipo='1', nome=f'Servidor sintético {i:05}',
            hostname=f'host-bench-{i:05}', fabricante='Fictício', sala=sala) for i in numeros], batch_size=500)
        Incidencia.objects.bulk_create([Incidencia(id=f'INC-BENCH-{i:05}', ativo_id=f'1A{i:05}',
            vulnerabilidade=vulnerabilidade) for i in numeros], batch_size=500)
    cliente = Client()
    cliente.force_login(usuario)
    sessao = cliente.session
    sessao['otp_device_id'] = dispositivo.persistent_id
    sessao['sauron_reauth_em'] = timezone.now().timestamp()
    sessao.save()
    medicoes = {}
    for nome, parametros in (('termo_comum', {'q': 'Servidor'}),
                             ('cursor_tardio', {'q': 'Servidor', 'depois': f'INC-BENCH-{opcoes.quantidade - 100:05}'}),
                             ('termo_inexistente', {'q': 'ausente-improvavel'})):
        tempos = []
        for _ in range(10):
            inicio = perf_counter()
            resposta = cliente.get('/api/montecarlo/incidencias/', parametros)
            tempos.append((perf_counter() - inicio) * 1000)
            if resposta.status_code != 200:
                raise RuntimeError(f'Busca retornou HTTP {resposta.status_code}.')
            total = len(resposta.json()['resultados'])
            if total != (0 if nome == 'termo_inexistente' else 25):
                raise RuntimeError('Número inesperado de resultados na página.')
        medicoes[nome] = {'mediana_ms': round(statistics.median(tempos), 2),
                          'maximo_ms': round(max(tempos), 2), 'repeticoes': len(tempos)}
    print(json.dumps({'banco': connection.vendor, 'ativos': opcoes.quantidade, 'incidencias': opcoes.quantidade,
        'medicoes': medicoes, 'metodo': 'Django Client, execução sequencial, 10 repetições por consulta',
        'limites': 'Dados sintéticos; sem rede, TLS, concorrência ou garantia de desempenho em produção.'}, ensure_ascii=False))
