from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, transaction
from django.urls import reverse

from inventario.aplicacao.scanner import gravar
from inventario.infraestrutura.auditoria import verificar_cadeia
from inventario.models import RegistroAuditoria, RelatorioScanner
from .base import BancoTeste


class FalhasScannerTeste(BancoTeste):
    def test_previa_invalida_gera_evento_sanitizado_e_nao_grava_relatorio(self):
        arquivo = SimpleUploadedFile('arquivo-secreto.json', b'{"senha":"valor-confidencial"}')
        resposta = self.client.post(reverse('scanner_importar'), {'ativo': self.a.pk, 'escopo': 'Teste',
            'origem': 'privada', 'formato': 'trivy', 'arquivo': arquivo})
        self.assertEqual(resposta.status_code, 200)
        evento = RegistroAuditoria.objects.get(acao='FALHA_SCANNER')
        self.assertEqual(evento.usuario_id, self.usuario.pk)
        self.assertEqual(evento.detalhes, {'formato': 'trivy', 'etapa': 'previa', 'erro': 'ARQUIVO_OU_CONTEXTO_INVALIDO'})
        self.assertFalse(RelatorioScanner.objects.exists())
        pagina = self.client.get(reverse('hub_historico_importacoes'))
        self.assertContains(pagina, 'Falha de scanner')
        self.assertContains(pagina, 'etapa previa')
        self.assertNotContains(pagina, 'valor-confidencial')
        self.assertNotIn('arquivo-secreto', str(evento.detalhes))
        self.assertTrue(verificar_cadeia(False)['integra'])

    def test_falha_de_gravacao_e_falha_de_auditoria_nao_ocultam_erro_original(self):
        with self.assertRaises(ValidationError):
            gravar(self.a.pk, 'Teste', 'Teste', b'{', self.usuario)
        self.assertEqual(RegistroAuditoria.objects.filter(acao='FALHA_SCANNER').get().detalhes['etapa'], 'gravacao')
        with patch('inventario.aplicacao.scanner.registrar_evento', side_effect=DatabaseError('privado')):
            with self.assertRaises(ValidationError):
                gravar(self.a.pk, 'Teste', 'Teste', b'{', self.usuario)
        self.assertFalse(RelatorioScanner.objects.exists())

    def test_formulario_invalido_nao_e_registrado_como_previa(self):
        self.client.post(reverse('scanner_importar'), {})
        self.assertFalse(RegistroAuditoria.objects.filter(acao='FALHA_SCANNER').exists())

    def test_formulario_com_arquivo_invalido_e_sanitizado(self):
        arquivo = SimpleUploadedFile('privado.json', b'segredo')
        resposta = self.client.post(reverse('scanner_importar'), {'formato': 'segredo', 'arquivo': arquivo})
        self.assertEqual(resposta.status_code, 200)
        evento = RegistroAuditoria.objects.get(acao='FALHA_SCANNER')
        self.assertEqual(evento.detalhes, {'formato': 'desconhecido', 'etapa': 'formulario', 'erro': 'ARQUIVO_OU_CONTEXTO_INVALIDO'})
        self.assertNotIn('privado', str(evento.detalhes))
        self.assertFalse(RelatorioScanner.objects.exists())

    def test_auditoria_participa_da_transacao_externa(self):
        with self.assertRaisesMessage(RuntimeError, 'reverter'):
            with transaction.atomic():
                with self.assertRaises(ValidationError):
                    gravar(self.a.pk, 'Teste', 'Teste', b'{', self.usuario)
                self.assertTrue(RegistroAuditoria.objects.filter(acao='FALHA_SCANNER').exists())
                raise RuntimeError('reverter')
        self.assertFalse(RegistroAuditoria.objects.filter(acao='FALHA_SCANNER').exists())
