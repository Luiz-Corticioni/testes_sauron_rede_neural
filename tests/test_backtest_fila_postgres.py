from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from unittest import skipUnless
from unittest.mock import patch

from django.db import connection

from inventario.aplicacao.fila_decisoes import consultar_fila
from inventario.models import Ativo, Incidencia, ObservacaoEPSS, Vulnerabilidade
from .base import BancoTeste


@skipUnless(connection.vendor == 'postgresql', 'Exige PostgreSQL de teste para comparar os dois bancos.')
class ParidadeFilaPostgres(BancoTeste):
    def test_fotografia_sintetica_mantem_ordem_e_regras(self):
        raiz = Path(__file__).resolve().parents[1]
        caminho = raiz / 'tests/fixtures/fila_atual_sintetica.json'
        dados = json.loads(caminho.read_text(encoding='utf-8'))
        resultado = subprocess.run([sys.executable, str(raiz / 'scripts/backtest_fila_atual.py'),
            str(caminho), '--orcamento', '3'], cwd=raiz, text=True, capture_output=True, timeout=120)
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        esperado = [(item['incidencia'], item['regra']) for item in json.loads(resultado.stdout)['ordem_fila']]
        ativos, vulnerabilidades = {}, {}
        for item in dados['incidencias']:
            if item['ativo'] not in ativos:
                numero = len(ativos) + 90000
                ativo = Ativo(id=f'9Z{numero:05}', id_numerico=numero, tipo='1', nome='Recorte fictício',
                    hostname=f'paridade-{numero}', fabricante='Teste', sala=self.sala, exposto_internet=item['exposto'])
                Ativo.objects.bulk_create([ativo])
                ativos[item['ativo']] = ativo
            if item['cve'] not in vulnerabilidades:
                epss = item['epss']
                obs = None
                if epss and epss['observacao_coerente']:
                    obs = ObservacaoEPSS.objects.create(cve_id=item['cve'], data=epss['data'], epss=epss['valor'],
                        percentil=0, assinatura=hashlib.sha256(item['cve'].encode()).hexdigest())
                vulnerabilidade = Vulnerabilidade(id=f'VUL-PAR-{len(vulnerabilidades):05}', cve_id=item['cve'],
                    descricao='Recorte fictício', categoria='OUTRA', cvss=item['cvss'], kev=item['kev'],
                    epss=epss['valor'] if epss else None, epss_data=epss['data'] if epss else None, epss_observacao=obs)
                Vulnerabilidade.objects.bulk_create([vulnerabilidade])
                vulnerabilidades[item['cve']] = vulnerabilidade
            Incidencia.objects.bulk_create([Incidencia(id=item['id'], ativo=ativos[item['ativo']],
                vulnerabilidade=vulnerabilidades[item['cve']], status=item['status'], detectada_em=item['detectada_em'],
                prazo_correcao=item['prazo'], decisao_pendente=item['decisao_pendente'],
                aceita_por=self.usuario if item['status'] == 'ACEITA' else None,
                aceita_ate=item.get('aceite_ate'), justificativa=item.get('aceite_justificativa', ''))])
        corte = datetime(2025, 1, 10, 12, tzinfo=timezone.utc)
        with patch('inventario.aplicacao.fila_decisoes.timezone.now', return_value=corte), \
                patch('inventario.aplicacao.fila_decisoes.timezone.localdate', return_value=corte.date()):
            obtido = list(consultar_fila(dados['politica']).filter(pk__in=[x['id'] for x in dados['incidencias']])
                          .values_list('pk', 'ordem_fila'))
        self.assertEqual(obtido, esperado)
