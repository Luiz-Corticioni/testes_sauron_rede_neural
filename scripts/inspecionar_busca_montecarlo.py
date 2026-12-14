"""Mede planos na base sintética criada pelo benchmark de 50 mil registros.

Escreve sessões no banco descartável; não use uma base operacional.
"""
import json
import os
from pathlib import Path
import statistics
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inventario.infraestrutura.ambiente_descartavel import configurar  # noqa: E402


def passos(no):
    return [{'tipo': no['Node Type'], 'tabela': no.get('Relation Name'), 'indice': no.get('Index Name'),
             'linhas': no.get('Actual Rows')}] + [item for sub in no.get('Plans', []) for item in passos(sub)]


def main():
    url = os.environ.get('DATABASE_URL', '')
    partes = urlsplit(url)
    if partes.scheme not in ('postgres', 'postgresql') or partes.path != '/alethion_benchmark_descartavel':
        raise SystemExit('Informe DATABASE_URL para o banco descartável exigido.')
    with TemporaryDirectory(prefix='alethion-inspecao-busca-') as pasta:
        configurar(pasta)
        os.environ['DATABASE_URL'] = url
        os.environ['SAURON_EXIGIR_POSTGRES'] = '1'
        import django
        django.setup()
        from django.contrib.auth import get_user_model
        from django.db import connection
        from django.test import Client
        from django.test.utils import CaptureQueriesContext
        from django.utils import timezone
        from django_otp.plugins.otp_totp.models import TOTPDevice
        from inventario.models import Ativo, Incidencia

        if connection.vendor != 'postgresql' or connection.settings_dict['NAME'] != 'alethion_benchmark_descartavel':
            raise SystemExit('Banco descartável incorreto')
        if Ativo.objects.count() != 50000 or Incidencia.objects.count() != 50000:
            raise SystemExit('A base precisa conter os 50 mil registros do benchmark sintético.')
        usuario = get_user_model().objects.get(username='benchmark')
        dispositivo = TOTPDevice.objects.get(user=usuario)
        cliente = Client()
        cliente.force_login(usuario)
        sessao = cliente.session
        sessao['otp_device_id'] = dispositivo.persistent_id
        sessao['sauron_reauth_em'] = timezone.now().timestamp()
        sessao.save()
        resultado = {}
        for nome, parametros in [('comum', {'q': 'Servidor'}), ('cursor', {'q': 'Servidor', 'depois': 'INC-BENCH-49900'}),
                                 ('ausente', {'q': 'ausente-improvavel'})]:
            tempos = []
            for _ in range(12):
                inicio = perf_counter()
                with CaptureQueriesContext(connection) as consultas:
                    resposta = cliente.get('/api/montecarlo/incidencias/', parametros)
                tempos.append((perf_counter() - inicio) * 1000)
                if resposta.status_code != 200:
                    raise RuntimeError(f'Busca retornou HTTP {resposta.status_code}.')
            sql = next(q['sql'] for q in consultas.captured_queries if 'inventario_incidencia' in q['sql'])
            with connection.cursor() as cursor:
                cursor.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' + sql)
                plano = cursor.fetchone()[0][0]
            resultado[nome] = {'mediana_ms': round(statistics.median(tempos), 2), 'resultado': len(resposta.json()['resultados']),
                               'tempo_plano_ms': round(plano['Execution Time'], 2), 'nos': passos(plano['Plan'])}
        connection.close()
        print(json.dumps(resultado, ensure_ascii=False))


if __name__ == '__main__':
    main()
