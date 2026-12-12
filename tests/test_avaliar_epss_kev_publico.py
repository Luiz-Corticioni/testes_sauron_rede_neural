import gzip
import json
from datetime import date

from django.test import SimpleTestCase
from scripts.avaliar_epss_kev_publico import avaliar


class AvaliacaoPublica(SimpleTestCase):
    def setUp(self):
        self.corte = date(2025, 1, 1)
        self.csv = ('#model_version:v-teste,score_date:2025-01-01T00:00:00+0000\n'
                    'cve,epss,percentile\nCVE-2024-0001,0.99,0.99\n'
                    'CVE-2024-0002,0.80,0.90\nCVE-2024-0003,0.10,0.20\n')
        self.catalogo = {'dateReleased': '2025-02-02T00:00:00Z', 'count': 2,
            'vulnerabilities': [{'cveID': 'CVE-2024-0001', 'dateAdded': '2024-12-31'},
                                {'cveID': 'CVE-2024-0002', 'dateAdded': '2025-01-20'}]}

    def avaliar(self, texto=None, catalogo=None, corte=None):
        return avaliar(gzip.compress((texto or self.csv).encode()),
                       json.dumps(catalogo or self.catalogo).encode(), corte or self.corte, 1, 42)

    def test_ordem_nao_inclui_kev_anterior_e_reproduz_resultado(self):
        r = self.avaliar()
        self.assertEqual(r['universo'], 2)
        self.assertEqual(r['eventos_kev_no_universo'], 1)
        self.assertEqual(r['epss']['inclusoes_kev'], 1)
        self.assertEqual(r['epss']['cobertura'], 1)
        self.assertEqual(r['aleatorio_esperado']['inclusoes_kev'], 0.5)
        self.assertEqual(r['aleatorio_esperado']['cobertura'], 0.5)
        self.assertEqual(r['aleatorio'], self.avaliar()['aleatorio'])
        self.assertIn('não avalia a fila', r['aviso'])

    def test_recusa_vazamento_temporal_duplicata_e_scores_invalidos(self):
        invalido = {**self.catalogo, 'dateReleased': '2025-01-15T00:00:00Z'}
        sem_fuso = {**self.catalogo, 'dateReleased': '2025-02-02T00:00:00'}
        ultimo_dia = {**self.catalogo, 'dateReleased': '2025-01-31T23:59:00Z'}
        anterior_utc = {**self.catalogo, 'dateReleased': '2025-01-31T00:30:00+02:00'}
        for kwargs in ({'catalogo': invalido}, {'catalogo': sem_fuso}, {'catalogo': ultimo_dia}, {'catalogo': anterior_utc},
                       {'corte': date(2025, 1, 2)},
                       {'texto': self.csv + 'CVE-2024-0003,0.1,0.2\n'},
                       {'texto': self.csv.replace('0.80', 'nan')},
                       {'texto': self.csv.replace('T00:00:00+0000', 'T12:55:00')},
                       {'texto': self.csv.replace('T00:00:00+0000', 'T00:30:00+02:00')},
                       {'texto': self.csv + 'CVE-2024-0004,0.1,0.2,extra\n'}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.avaliar(**kwargs)

    def test_aceita_horario_utc_publicado_no_mesmo_dia(self):
        resultado = self.avaliar(texto=self.csv.replace('T00:00:00+0000', 'T12:55:00Z'))
        self.assertEqual(resultado['epss_publicado_em'], '2025-01-01T12:55:00+00:00')

    def test_janela_sem_eventos_nao_inventa_cobertura(self):
        catalogo = {'dateReleased': '2025-02-02T00:00:00Z', 'count': 0, 'vulnerabilities': []}
        resultado = self.avaliar(catalogo=catalogo)
        self.assertIsNone(resultado['epss']['cobertura'])
        self.assertIsNone(resultado['aleatorio_esperado']['cobertura'])
