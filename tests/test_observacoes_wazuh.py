import json
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from inventario.aplicacao.observacoes import importar, preparar, revisar
from inventario.dominio.observacoes import extrair
from inventario.models import Incidencia, ObservacaoImportada, RelacaoAtivos
from .base import BancoTeste


@override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
class ObservacoesWazuh(BancoTeste):
    def setUp(self):
        super().setUp()
        self.instante = timezone.now() - timedelta(days=1)
        self.alerta = {"timestamp": self.instante.isoformat(), "id": "1690363267.663636",
            "rule": {"id": "100003", "level": 5, "description": "segredo de regra"},
            "agent": {"id": "002", "name": "host reservado", "ip": "192.0.2.1"},
            "full_log": "token confidencial", "data": {"password": "segredo"}}
        self.meta = {"fonte": "wazuh-laboratorio", "versao": "perfil-1", "confianca": "MEDIA",
                     "observado_em": timezone.now().isoformat(), "usuario": self.usuario}

    def conteudo(self, alerta=None):
        return json.dumps(alerta or self.alerta).encode()

    def test_minimizacao_timestamp_e_importacao_idempotente(self):
        antes_inc, antes_rel = Incidencia.objects.count(), RelacaoAtivos.objects.count()
        conteudo = self.conteudo()
        previa = preparar("wazuh", conteudo, **self.meta)
        self.assertNotIn("confidencial", json.dumps(previa))
        self.assertNotIn("host reservado", json.dumps(previa))
        self.assertNotIn("192.0.2.1", json.dumps(previa))
        self.assertEqual(importar("wazuh", conteudo, **self.meta)["novos"], 1)
        self.assertEqual(importar("wazuh", conteudo, **(self.meta | {"observado_em": timezone.now().isoformat()}))["repetidos"], 1)
        obs = ObservacaoImportada.objects.get()
        self.assertEqual(obs.tipo, "ALERTA")
        self.assertEqual(obs.observado_em, self.instante)
        self.assertEqual(set(obs.dados), {"alerta_id", "agente_id", "regra_id", "nivel_regra", "alerta_em"})
        revisar(obs.pk, "INCONCLUSIVA", "Avaliação ainda necessária", self.usuario)
        self.assertEqual(Incidencia.objects.count(), antes_inc)
        self.assertEqual(RelacaoAtivos.objects.count(), antes_rel)

    def test_formatos_e_recusa_dados_invalidos_ou_conflitantes(self):
        a = self.alerta
        outro = {**a, "id": "outro.1"}
        for conteudo in (json.dumps([a, outro]).encode(), self.conteudo() + b"\n" + self.conteudo(outro) + b"\n"):
            self.assertEqual(len(extrair("wazuh", conteudo)[0]), 2)
        for doc in ({**a, "timestamp": "2026-12-01T10:00:00"}, {**a, "agent": {"id": "host@example.com"}},
                    {**a, "rule": {"id": "1", "level": True}}, {**a, "timestamp": "2099-01-01T00:00:00Z"}):
            with self.subTest(doc=doc), self.assertRaises(ValidationError):
                preparar("wazuh", self.conteudo(doc), **self.meta)
        with self.assertRaises(ValueError):
            extrair("wazuh", self.conteudo() + b'\n{"id":')
        with self.assertRaises(ValueError):
            extrair("wazuh", b'{"id":"1","id":"2"}')
        importar("wazuh", self.conteudo(), **self.meta)
        conflito = {**a, "rule": {**a["rule"], "level": 10}}
        with self.assertRaises(ValidationError):
            importar("wazuh", self.conteudo(conflito), **self.meta)
        self.assertEqual(ObservacaoImportada.objects.count(), 1)

    def test_interface_exige_previa_e_confirma_mesmo_arquivo(self):
        dados = {k: v for k, v in self.meta.items() if k != "usuario"} | {"formato": "wazuh"}
        def enviar(confirmacao=""):
            return self.client.post("/observacoes/importar/", dados | {"confirmacao": confirmacao,
                "arquivo": SimpleUploadedFile("alertas.json", self.conteudo())})
        previa = enviar()
        self.assertContains(previa, "nenhuma gravação ainda")
        self.assertContains(previa, "ALERTA")
        self.assertNotContains(previa, "token confidencial")
        self.assertFalse(ObservacaoImportada.objects.exists())
        token = previa.context["form"].initial["confirmacao"]
        self.assertEqual(enviar(token).status_code, 302)
        self.assertEqual(ObservacaoImportada.objects.count(), 1)

    def test_interface_informa_contrato_e_limites_sem_alegar_compatibilidade(self):
        pagina = self.client.get('/observacoes/importar/')
        self.assertContains(pagina, ObservacaoImportada.VERSAO)
        self.assertContains(pagina, 'A versão da fonte é declarada')
        self.assertContains(pagina, 'não é validada contra versões do Wazuh')
        self.assertContains(pagina, 'não comprova conexão')
        self.assertContains(pagina, '5.000 alertas')
