from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, transaction
from django.test import override_settings
from django.urls import reverse

from inventario.aplicacao.documentos import LEITURA
from inventario.aplicacao.observacoes import importar as importar_observacoes, registrar_falha as falha_observacoes
from inventario.aplicacao.scanner import gravar
from inventario.infraestrutura.falhas_importacao import ler, registrar
from inventario.models import RegistroAuditoria
from .base import BancoTeste


class DiagnosticoImportacoesTeste(BancoTeste):
    def test_diagnostico_sobrevive_a_rollback_e_falha_da_auditoria(self):
        with self.assertRaisesMessage(RuntimeError, 'reverter'):
            with transaction.atomic():
                with self.assertRaises(ValidationError):
                    gravar(self.a.pk, 'escopo', 'origem', b'{', self.usuario)
                raise RuntimeError('reverter')
        self.assertFalse(RegistroAuditoria.objects.filter(acao='FALHA_SCANNER').exists())
        self.assertEqual(ler('scanner')['etapa'], 'gravacao')
        with patch('inventario.aplicacao.scanner.registrar_evento', side_effect=DatabaseError('segredo')):
            with self.assertRaises(ValidationError):
                gravar(self.a.pk, 'escopo', 'origem', b'{', self.usuario)
        self.assertEqual(ler('scanner')['formato'], 'trivy')

    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
    def test_falha_de_banco_em_observacoes_gera_sinal_sem_ocultar_erro(self):
        with patch('inventario.aplicacao.observacoes._importar', side_effect=DatabaseError('erro original')):
            with patch('inventario.aplicacao.observacoes.travar_escrita', side_effect=DatabaseError('erro auditoria')):
                with self.assertRaisesMessage(DatabaseError, 'erro original'):
                    importar_observacoes('wazuh', b'{}', 'fonte', '1', 'data', 'MEDIA', self.usuario)
        self.assertEqual(ler('observacoes')['etapa'], 'gravacao')
        self.assertFalse(RegistroAuditoria.objects.filter(acao='FALHA_OBSERVACOES').exists())

    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
    def test_falha_de_banco_na_previa_gera_sinal_e_preserva_excecao(self):
        dados = {'formato': 'wazuh', 'fonte': 'fonte', 'versao': '1', 'confianca': 'MEDIA',
                 'observado_em': '2026-11-01T12:00:00Z', 'arquivo': SimpleUploadedFile('privado.json', b'{}')}
        with patch('inventario.web.views_observacoes.preparar', side_effect=DatabaseError('erro original')):
            with self.assertRaisesMessage(DatabaseError, 'erro original'):
                self.client.post(reverse('observacoes_importar'), dados)
        self.assertEqual(ler('observacoes')['etapa'], 'previa')

    def test_falha_de_io_na_previa_scanner_gera_sinal_e_preserva_excecao(self):
        dados = {'ativo': self.a.pk, 'escopo': 'Teste', 'origem': 'Teste', 'formato': 'trivy',
                 'arquivo': SimpleUploadedFile('privado.json', b'{}')}
        with patch('inventario.web.views_scanner.extrair_relatorio', side_effect=OSError('erro original')):
            resposta = self.client.post(reverse('scanner_importar'), dados)
        self.assertEqual(resposta.status_code, 503)
        self.assertNotContains(resposta, 'erro original', status_code=503)
        self.assertEqual(ler('scanner')['etapa'], 'previa')

    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
    def test_sanitizacao_limite_e_falha_de_escrita_nao_expoem_dados(self):
        with self.assertLogs('inventario.infraestrutura.falhas_importacao', level='WARNING') as logs:
            registrar('observacoes', 'senha-privada', 'arquivo-privado')
        dados = ler('observacoes')
        self.assertEqual((dados['formato'], dados['etapa']), ('desconhecido', 'desconhecida'))
        self.assertNotIn('privado', str(dados) + str(logs.output))
        with patch('inventario.infraestrutura.falhas_importacao.salvar_json_atomico', side_effect=OSError('segredo')):
            with self.assertLogs('inventario.infraestrutura.falhas_importacao', level='WARNING') as logs:
                falha_observacoes('wazuh', self.usuario, etapa='previa')
        self.assertNotIn('segredo', str(logs.output))
        self.assertEqual(ler('observacoes'), dados)
        self.assertTrue(RegistroAuditoria.objects.filter(acao='FALHA_OBSERVACOES').exists())
        with patch('inventario.infraestrutura.falhas_importacao.salvar_json_atomico', side_effect=OSError('segredo')):
            with self.assertRaises(ValidationError):
                gravar(self.a.pk, 'escopo', 'origem', b'{', self.usuario)

    def test_arquivo_invalidado_e_ultima_escrita_concorrente(self):
        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(lambda _: registrar('scanner', 'trivy', 'previa'), range(16)))
        self.assertEqual(ler('scanner')['etapa'], 'previa')
        caminho = settings.DATA_DIR / 'diagnostico_importacoes' / 'scanner.json'
        self.assertLessEqual(caminho.stat().st_size, 1024)
        caminho.write_text('{"formato": "trivy", "etapa": "previa", "data": "sem-fuso"}', encoding='utf-8')
        self.assertIsNone(ler('scanner'))
        caminho.write_text('x' * 1025, encoding='utf-8')
        self.assertIsNone(ler('scanner'))
        with self.assertRaises(ValueError):
            registrar('../fora', 'trivy', 'previa')

    def test_exibicao_exige_auditoria_e_permissao_da_fonte(self):
        registrar('scanner', 'osv', 'previa')
        registrar('observacoes', 'wazuh', 'gravacao')
        usuario = get_user_model().objects.create_user('auditor-scanner-diagnostico')
        nomes = [permissao.split('.')[1] for permissao in LEITURA] + ['view_registroauditoria']
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('hub_historico_importacoes'))
        self.assertContains(pagina, 'formato osv')
        self.assertNotContains(pagina, 'wazuh')
        self.assertContains(pagina, 'não pertence à cadeia de auditoria')
        usuario.user_permissions.clear()
        self.autenticar(usuario)
        self.assertEqual(self.client.get(reverse('hub_historico_importacoes')).status_code, 403)
