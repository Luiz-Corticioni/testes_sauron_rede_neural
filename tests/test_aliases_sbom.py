import hashlib
from contextlib import closing
import json
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import Client, override_settings
from django.urls import reverse

from inventario.aplicacao.aliases_sbom import contexto_aviso, revisar_alias
from inventario.aplicacao.documentos import LEITURA, importar
from inventario.models import AchadoComponente, AvisoSBOM, Incidencia, RegistroAuditoria, RevisaoAliasSBOM
from .base import BancoTesteComBackup


class RevisaoAliasTeste(BancoTesteComBackup):
    def setUp(self):
        super().setUp()
        bruto = (Path(__file__).parent / 'fixtures' / 'cyclonedx_16_publico_1074614.json').read_bytes()
        resultado = importar(self.a.pk, bruto, self.usuario, 'Laboratório', 'Fonte fictícia', aplicar=True)
        self.aviso = AvisoSBOM.objects.select_related('item__documento', 'item__software').get(
            item__documento_id=resultado['documento'], identificador='GHSA-2FQR-MR3J-6WP8')
        self.url = reverse('revisao_alias_sbom', args=[self.aviso.pk])

    def formulario(self):
        pagina = self.client.get(self.url)
        self.assertContains(pagina, 'CVE-2026-54279')
        return {'cve': 'CVE-2026-54279', 'classificacao': 'EQUIVALENTE',
                'justificativa': 'Fontes examinadas para este documento',
                'confirmacao': pagina.context['form'].initial['confirmacao']}

    def test_revisao_exige_referencia_e_nao_altera_incidencia(self):
        antes = list(Incidencia.objects.values_list('pk', 'status'))
        form = self.formulario()
        self.assertContains(self.client.get('/documentos/avisos/'), self.url)
        self.assertEqual(self.client.post(self.url, form).status_code, 302)
        revisao = RevisaoAliasSBOM.objects.get()
        self.assertEqual((revisao.aviso_id, revisao.cve_id, revisao.autor_id),
                         (self.aviso.pk, 'CVE-2026-54279', self.usuario.pk))
        self.assertTrue(RegistroAuditoria.objects.filter(acao='REVISAR_ALIAS_SBOM', entidade_id=str(revisao.pk)).exists())
        evento = RegistroAuditoria.objects.get(acao='REVISAR_ALIAS_SBOM', entidade_id=str(revisao.pk))
        self.assertEqual(evento.detalhes['justificativa_sha256'], hashlib.sha256(revisao.justificativa.encode()).hexdigest())
        self.assertFalse(AchadoComponente.objects.exists())
        self.assertEqual(list(Incidencia.objects.values_list('pk', 'status')), antes)
        self.assertContains(self.client.get(self.url), 'Contexto da fonte corresponde')
        self.assertEqual(self.client.post(self.url, form).status_code, 302)
        self.assertEqual(RevisaoAliasSBOM.objects.count(), 1)
        resposta = self.client.post(self.url, form | {'justificativa': 'Dados diferentes'})
        self.assertContains(resposta, 'Confirmação já utilizada com outros dados')
        self.assertEqual(RevisaoAliasSBOM.objects.count(), 1)
        self.assertEqual(self.client.post(self.url, self.formulario() | {'cve': 'CVE-2020-12345'}).status_code, 200)
        self.assertEqual(RevisaoAliasSBOM.objects.count(), 1)

    def test_token_usuario_contexto_e_fonte_divergente(self):
        form = self.formulario()
        leitor = get_user_model().objects.create_user('outro-revisor')
        nomes = [p.split('.')[1] for p in LEITURA] + ['add_software', 'add_incidencia']
        leitor.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(leitor)
        self.assertContains(self.client.post(self.url, form), 'Confirmação inválida')
        self.assertFalse(RevisaoAliasSBOM.objects.exists())
        self.autenticar(self.usuario)
        self.aviso.cves_referenciadas = ['CVE-2020-12345']
        self.aviso.save(update_fields=['cves_referenciadas'])
        self.assertContains(self.client.get(self.url), 'Índice ou componente diverge')
        self.assertEqual(self.client.post(self.url, form).status_code, 200)
        self.assertFalse(RevisaoAliasSBOM.objects.exists())

    def test_historico_avisa_quando_documento_muda(self):
        form = self.formulario()
        self.assertEqual(self.client.post(self.url, form).status_code, 302)
        novo_form = self.formulario()
        doc = self.aviso.item.documento
        conteudo = json.loads(doc.conteudo)
        conteudo['metadata']['observacao-teste'] = 'alteração fictícia'
        from inventario.dominio.documentos import serializar
        doc.conteudo = serializar(conteudo)
        doc.sha256 = hashlib.sha256(doc.conteudo.encode()).hexdigest()
        doc.save(update_fields=['conteudo', 'sha256'])
        self.assertContains(self.client.get(self.url), 'Contexto atual indisponível ou diferente')
        self.assertContains(self.client.post(self.url, novo_form), 'O contexto mudou')
        self.assertEqual(RevisaoAliasSBOM.objects.count(), 1)

    def test_permissoes_csrf_e_rollback_da_auditoria(self):
        form = self.formulario()
        csrf = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, csrf)
        self.assertEqual(csrf.post(self.url, form).status_code, 403)
        leitor = get_user_model().objects.create_user('leitor-alias')
        nomes = [p.split('.')[1] for p in LEITURA]
        leitor.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(leitor)
        self.assertContains(self.client.get(self.url), 'não registrar revisão')
        self.assertEqual(self.client.post(self.url, form).status_code, 403)
        with self.assertRaises(PermissionDenied):
            revisar_alias(self.aviso.pk, 'CVE-2026-54279', 'EQUIVALENTE', 'Teste',
                          contexto_aviso(self.aviso), uuid4(), leitor)
        with patch('inventario.aplicacao.aliases_sbom.registrar_evento', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                revisar_alias(self.aviso.pk, 'CVE-2026-54279', 'EQUIVALENTE', 'Teste',
                              contexto_aviso(self.aviso), uuid4(), self.usuario)
        self.assertFalse(RevisaoAliasSBOM.objects.exists())

    def test_revisao_e_preservada_em_backup_e_exportacao(self):
        from cryptography.fernet import Fernet
        from django.conf import settings
        import sqlite3
        from inventario.infraestrutura.backup import backup_sqlite, restaurar_backup
        from inventario.infraestrutura.exportacao import inventario_completo

        self.assertEqual(self.client.post(self.url, self.formulario()).status_code, 302)
        exportado = inventario_completo()['colecoes']['revisaoaliassbom']
        self.assertEqual(exportado[0]['cve_id'], 'CVE-2026-54279')
        with override_settings(SAURON_BACKUP_KEY=Fernet.generate_key().decode()):
            destino = settings.DATA_DIR / 'aliases-restaurados.sqlite3'
            restaurar_backup(backup_sqlite(), destino)
        with closing(sqlite3.connect(destino)) as db:
            self.assertEqual(db.execute('select cve_id, classificacao from inventario_revisaoaliassbom').fetchone(),
                             ('CVE-2026-54279', 'EQUIVALENTE'))

    @skipUnless(connection.vendor == 'postgresql', 'Exige PostgreSQL descartável para concorrência real.')
    def test_confirmacoes_concorrentes_nao_duplicam_revisao(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import close_old_connections, connections

        barreira, nonce, contexto = Barrier(2), uuid4(), contexto_aviso(self.aviso)
        def executar(_):
            close_old_connections()
            try:
                usuario = get_user_model().objects.get(pk=self.usuario.pk)
                barreira.wait(timeout=10)
                revisao, nova = revisar_alias(self.aviso.pk, 'CVE-2026-54279', 'INCONCLUSIVO',
                    'Revisão concorrente', contexto, nonce, usuario)
                return revisao.pk, nova
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(executar, range(2)))
        self.assertEqual(resultados[0][0], resultados[1][0])
        self.assertEqual(sorted(nova for _, nova in resultados), [False, True])
        self.assertEqual(RevisaoAliasSBOM.objects.count(), 1)
        self.assertEqual(RegistroAuditoria.objects.filter(acao='REVISAR_ALIAS_SBOM').count(), 1)
