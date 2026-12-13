
import sqlite3
import os
import json
from unittest.mock import patch
from contextlib import closing
from datetime import timedelta
from django.utils import timezone
from django.test import override_settings
from cryptography.fernet import Fernet
from inventario.infraestrutura.backup import backup_sqlite, restaurar_backup
from inventario.models import RegistroAuditoria
from .base import BancoTesteComBackup


class R17(BancoTesteComBackup):
    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
    def test_backup_cifrado_e_restauracao_limpa(self):
        from django.conf import settings
        from django.contrib.auth.models import Group, Permission
        from django.contrib.sessions.models import Session
        from inventario.models import ComparacaoMonteCarlo
        from inventario.models import ObservacaoImportada
        from inventario.aplicacao.observacoes import importar, revisar
        ComparacaoMonteCarlo.objects.create(documento={'formato': 'ensaio', 'valor': 123}, criado_por=self.usuario)
        regra = {"rules": [{"id": "R1", "acao": "allow", "origem_ativo": self.a.pk,
                            "destino_ativo": self.b.pk, "escopo": "Rede", "protocolo": "tcp", "porta": 443}]}
        importar("firewall", json.dumps(regra).encode(), fonte="laboratorio", versao="1",
                 observado_em=(timezone.now()-timedelta(days=1)).isoformat(), confianca="MEDIA", usuario=self.usuario)
        revisao = revisar(ObservacaoImportada.objects.get().pk, "RELACAO_CRIADA", "Verificação",
                          self.usuario, timezone.localdate()+timedelta(days=30))
        grupo = Group.objects.create(name="Equipe de recuperação")
        grupo.permissions.add(Permission.objects.get(content_type__app_label="inventario", codename="view_ativo"))
        self.usuario.groups.add(grupo)
        Session.objects.create(session_key="expirada",session_data="",expire_date=timezone.now()-timedelta(days=1))
        chave=Fernet.generate_key().decode()
        destino=settings.DATA_DIR/"restaurado.sqlite3"
        with override_settings(SAURON_BACKUP_KEY=chave, SAURON_BACKUP_DESTINO_ADICIONAL=settings.DATA_DIR/"copia"):
            backup=backup_sqlite()
            self.assertNotIn(b"VUL-RCE",backup.read_bytes())
            with patch.dict(os.environ, {'SAURON_EXIGIR_POSTGRES': '1'}):
                restaurar_backup(backup,destino)
            with closing(sqlite3.connect(destino)) as banco:
                self.assertEqual(banco.execute("SELECT count(*) FROM inventario_ativo").fetchone()[0],2)
                self.assertEqual(banco.execute("SELECT count(*) FROM inventario_comparacaomontecarlo").fetchone()[0], 1)
                versao = banco.execute("SELECT versao_relacao FROM inventario_revisaoobservacao WHERE id=?", (revisao.pk,)).fetchone()[0]
                self.assertEqual(str(versao), str(revisao.versao_relacao.replace(tzinfo=None)))
                self.assertEqual(banco.execute("SELECT count(*) FROM django_session WHERE session_key='expirada'").fetchone()[0],0)
                self.assertEqual(banco.execute("SELECT count(*) FROM auth_user_groups").fetchone()[0],1)
                self.assertEqual(banco.execute("SELECT count(*) FROM auth_group_permissions").fetchone()[0],1)
                self.assertEqual(banco.execute("SELECT count(*) FROM inventario_registroauditoria").fetchone()[0],
                                 RegistroAuditoria.objects.count())
            with self.assertRaises(ValueError):
                restaurar_backup(backup,destino)
            with override_settings(SAURON_BACKUP_KEY=Fernet.generate_key().decode()), self.assertRaises(ValueError):
                restaurar_backup(backup,settings.DATA_DIR/"chave-errada.sqlite3")

