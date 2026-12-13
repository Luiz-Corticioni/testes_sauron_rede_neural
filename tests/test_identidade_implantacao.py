import os
from unittest.mock import patch

from django.db import DatabaseError
from django.test import TestCase

from inventario.infraestrutura.identidade_implantacao import (
    comparar_identidade_implantacao, identidade_implantacao,
)


class IdentidadeImplantacao(TestCase):
    def test_compara_declaracoes_validas_e_migracoes_observadas(self):
        declaracoes = {'SAURON_REVISAO_DECLARADA': 'a' * 40,
                       'SAURON_IMAGEM_SHA256_DECLARADO': 'sha256:' + 'b' * 64}
        with patch.dict(os.environ, declaracoes):
            observado = identidade_implantacao()
            self.assertGreater(observado['migracoes']['quantidade'], 0)
            self.assertEqual(len(observado['migracoes']['sha256']), 64)
            self.assertTrue(all(comparar_identidade_implantacao(observado, identidade_implantacao()).values()))
            alterado = dict(observado, revisao_declarada='c' * 40)
            self.assertFalse(comparar_identidade_implantacao(alterado, observado)['revisao_declarada'])
            alterado = dict(observado, migracoes={'quantidade': 0, 'sha256': '0' * 64})
            self.assertFalse(comparar_identidade_implantacao(alterado, observado)['migracoes'])

    def test_valores_invalidos_ou_legados_nao_sao_tratados_como_verificados(self):
        with patch.dict(os.environ, {'SAURON_REVISAO_DECLARADA': 'segredo', 'SAURON_IMAGEM_SHA256_DECLARADO': 'inválida'}):
            observado = identidade_implantacao()
        self.assertIsNone(observado['revisao_declarada'])
        self.assertIsNone(observado['imagem_sha256_declarado'])
        self.assertFalse(comparar_identidade_implantacao(observado, observado)['revisao_declarada'])
        self.assertFalse(any(comparar_identidade_implantacao(None, observado).values()))
        self.assertNotIn('segredo', str(observado))

    def test_migracoes_indisponiveis_nao_sao_tratadas_como_iguais(self):
        with patch('inventario.infraestrutura.identidade_implantacao.MigrationRecorder.Migration.objects') as objetos:
            objetos.using.side_effect = DatabaseError('falha simulada')
            observado = identidade_implantacao()
        self.assertIsNone(observado['migracoes'])
        self.assertFalse(comparar_identidade_implantacao(observado, observado)['migracoes'])
