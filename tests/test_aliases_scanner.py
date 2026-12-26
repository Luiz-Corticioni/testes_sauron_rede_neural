import hashlib
from contextlib import closing
import json
from unittest import skipUnless
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import Client
from django.urls import reverse

from inventario.aplicacao.aliases_scanner import contexto_alias, indexar_arquivo, revisar_alias
from inventario.aplicacao.documentos import LEITURA
from inventario.aplicacao.scanner import gravar
from inventario.models import AliasScanner, Incidencia, RegistroAuditoria, RevisaoAliasScanner
from .base import BancoTesteComBackup


class AliasScannerTeste(BancoTesteComBackup):
    def setUp(self):
        super().setUp()
        doc = {'results': [{'packages': [{'package': {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI'},
            'vulnerabilities': [{'id': 'GHSA-2fqr-mr3j-6wp8', 'aliases': ['CVE-2024-12345']}]}]}]}
        self.bruto = json.dumps(doc).encode()
        self.relatorio, _ = gravar(self.a.pk, 'teste', 'origem', self.bruto, self.usuario,
                                   formato='osv', observado_em='2026-11-01T12:00:00Z')
        self.arquivo = self.relatorio.arquivos_origem.get()
        self.alias = AliasScanner.objects.get()
        self.url = reverse('revisao_alias_scanner', args=[self.alias.pk])

    def formulario(self):
        resposta = self.client.get(self.url)
        self.assertContains(resposta, 'CVE-2024-12345')
        self.assertContains(resposta, 'origem declarada: OSV-Scanner: origem')
        self.assertContains(resposta, 'mesmo registro de vulnerabilidade OSV')
        return {'classificacao': 'INCONCLUSIVO', 'justificativa': 'Examinar a fonte original',
                'confirmacao': resposta.context['form'].initial['confirmacao']}

    def test_indice_revisao_auditoria_e_idempotencia(self):
        antes = list(Incidencia.objects.values_list('pk', 'status'))
        self.assertEqual((self.alias.ghsa, self.alias.cve, self.alias.pacote),
                         ('GHSA-2FQR-MR3J-6WP8', 'CVE-2024-12345', 'PyPI:lib'))
        self.assertContains(self.client.get(reverse('scanner_aliases') + '?identificador=ghsa-2fqr-mr3j-6wp8'), self.url)
        self.assertEqual(indexar_arquivo(self.arquivo.pk, self.usuario), 0)
        form = self.formulario()
        self.assertEqual(self.client.post(self.url, form).status_code, 302)
        self.assertEqual(self.client.post(self.url, form).status_code, 302)
        self.assertContains(self.client.post(self.url, form | {'justificativa': 'Outro conteúdo'}), 'Confirmação já utilizada')
        revisao = RevisaoAliasScanner.objects.get()
        evento = RegistroAuditoria.objects.get(acao='REVISAR_ALIAS_SCANNER', entidade_id=str(revisao.pk))
        self.assertEqual(evento.detalhes['justificativa_sha256'], hashlib.sha256(revisao.justificativa.encode()).hexdigest())
        self.assertEqual(list(Incidencia.objects.values_list('pk', 'status')), antes)
        self.assertContains(self.client.get(self.url), 'Contexto dos metadados corresponde')

    def test_indice_e_contexto_divergentes_bloqueiam_gravacao(self):
        form = self.formulario()
        meta = self.arquivo.identificadores
        meta.dados['outro'] = 'metadado alterado'
        meta.save(update_fields=['dados'])
        self.assertContains(self.client.post(self.url, form), 'O contexto mudou')
        meta.dados['pares_ghsa_cve'] = []
        meta.save(update_fields=['dados'])
        self.assertContains(self.client.get(self.url), 'Índice diverge')
        with self.assertRaises(ValidationError):
            indexar_arquivo(self.arquivo.pk, self.usuario)
        self.assertFalse(RevisaoAliasScanner.objects.exists())

    def test_alterar_origem_invalida_confirmacao_e_sinaliza_historico(self):
        form = self.formulario()
        self.assertEqual(self.client.post(self.url, form).status_code, 302)
        form = self.formulario()
        self.relatorio.origem = 'Origem alterada'
        self.relatorio.save(update_fields=['origem'])
        self.assertContains(self.client.post(self.url, form), 'O contexto mudou')
        self.assertContains(self.client.get(self.url), 'Contexto atual indisponível ou diferente')
        self.assertEqual(RevisaoAliasScanner.objects.count(), 1)

    def test_sem_permissao_csrf_token_e_rollback(self):
        form = self.formulario()
        csrf = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, csrf)
        self.assertEqual(csrf.post(self.url, form).status_code, 403)
        leitor = get_user_model().objects.create_user('leitor-scanner-alias')
        nomes = [p.split('.')[1] for p in LEITURA]
        leitor.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(leitor)
        self.assertContains(self.client.get(self.url), 'não registrar revisão')
        self.assertEqual(self.client.post(self.url, form).status_code, 403)
        with self.assertRaises(PermissionDenied):
            indexar_arquivo(self.arquivo.pk, leitor)
        with patch('inventario.aplicacao.aliases_scanner.registrar_evento', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                revisar_alias(self.alias.pk, 'INCONCLUSIVO', 'Justificativa', contexto_alias(self.alias), uuid4(), self.usuario)
        self.assertFalse(RevisaoAliasScanner.objects.exists())

    def test_reindexacao_anterior_idempotente_e_arquivo_isolado(self):
        AliasScanner.objects.all().delete()
        url = reverse('indexar_aliases_scanner', args=[self.relatorio.pk, self.arquivo.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(AliasScanner.objects.count(), 1)
        self.assertEqual(self.client.post(reverse('indexar_aliases_scanner', args=[self.relatorio.pk, self.arquivo.pk + 100])).status_code, 404)
        meta = self.arquivo.identificadores
        meta.versao = 'sauron.osv-purl/4'
        meta.save(update_fields=['versao'])
        with self.assertRaises(ValidationError):
            indexar_arquivo(self.arquivo.pk, self.usuario)

    def test_arquivos_distintos_nao_compartilham_revisao(self):
        outro = json.loads(self.bruto)
        outro['extra'] = 'outros bytes, mesmo resumo de achados'
        relatorio, novo = gravar(self.a.pk, 'teste', 'origem', json.dumps(outro).encode(), self.usuario,
                                 formato='osv', observado_em='2026-11-01T12:00:00Z')
        self.assertFalse(novo)
        self.assertEqual(relatorio.pk, self.relatorio.pk)
        segundo = AliasScanner.objects.exclude(pk=self.alias.pk).get()
        self.assertNotEqual(segundo.arquivo_id, self.alias.arquivo_id)
        self.assertEqual(self.client.post(self.url, self.formulario()).status_code, 302)
        self.assertFalse(segundo.revisoes.exists())

    def test_exportacao_e_backup_preservam_alias_e_contexto(self):
        import sqlite3
        from cryptography.fernet import Fernet
        from django.conf import settings
        from django.test import override_settings
        from inventario.infraestrutura.backup import backup_sqlite, restaurar_backup
        from inventario.infraestrutura.exportacao import inventario_completo
        self.assertEqual(self.client.post(self.url, self.formulario()).status_code, 302)
        colecoes = inventario_completo()['colecoes']
        self.assertEqual(colecoes['aliasscanner'][0]['arquivo_id'], self.arquivo.pk)
        self.assertEqual(colecoes['revisaoaliasscanner'][0]['alias_id'], self.alias.pk)
        self.assertEqual(colecoes['arquivorelatorioscanner'][0]['id'], self.arquivo.pk)
        self.assertTrue(colecoes['identificadoresarquivoscanner'])
        with override_settings(SAURON_BACKUP_KEY=Fernet.generate_key().decode()):
            destino = settings.DATA_DIR / 'scanner-aliases-restaurados.sqlite3'
            restaurar_backup(backup_sqlite(), destino)
        with closing(sqlite3.connect(destino)) as db:
            self.assertEqual(db.execute('select ghsa, cve from inventario_aliasscanner').fetchone(),
                             ('GHSA-2FQR-MR3J-6WP8', 'CVE-2024-12345'))
            self.assertEqual(db.execute('select classificacao from inventario_revisaoaliasscanner').fetchone(),
                             ('INCONCLUSIVO',))

    def test_backup_antes_do_campo_alvo_preserva_alias_antigo(self):
        from cryptography.fernet import Fernet
        from django.db.migrations.recorder import MigrationRecorder
        from django.test import override_settings
        from inventario.infraestrutura.backup import backup_sqlite
        chave = Fernet.generate_key()
        aplicadas = MigrationRecorder(connection).applied_migrations()
        anteriores = {k: v for k, v in aplicadas.items() if k != ('inventario', '0067_aliasscanner_alvo_sha256')}
        with override_settings(SAURON_BACKUP_KEY=chave.decode()), patch.object(MigrationRecorder, 'applied_migrations', return_value=anteriores):
            itens = json.loads(Fernet(chave).decrypt(backup_sqlite().read_bytes()))
        alias = next(item for item in itens if item['model'] == 'inventario.aliasscanner')
        self.assertEqual(alias['fields']['cve'], 'CVE-2024-12345')
        self.assertNotIn('alvo_sha256', alias['fields'])

    @skipUnless(connection.vendor == 'postgresql', 'Exige PostgreSQL para concorrência real.')
    def test_confirmacoes_concorrentes(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import close_old_connections, connections
        barreira, nonce, contexto = Barrier(2), uuid4(), contexto_alias(self.alias)
        def executar(_):
            close_old_connections()
            try:
                usuario = get_user_model().objects.get(pk=self.usuario.pk)
                barreira.wait(timeout=10)
                revisao, nova = revisar_alias(self.alias.pk, 'INCONCLUSIVO', 'Revisão concorrente', contexto, nonce, usuario)
                return revisao.pk, nova
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(executar, range(2)))
        self.assertEqual(resultados[0][0], resultados[1][0])
        self.assertEqual(sorted(nova for _, nova in resultados), [False, True])
        self.assertEqual(RevisaoAliasScanner.objects.count(), 1)
