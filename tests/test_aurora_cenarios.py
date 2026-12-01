from datetime import date
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.db import transaction
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice

from inventario.aplicacao.aurora_cenarios import PERFIS, catalogo
from inventario.aplicacao.montecarlo import calcular_montecarlo
from inventario.aplicacao.servicos import calcular_risco_banco
from inventario.matematica.cvss import CalculadoraCVSS31
from inventario.models import Ativo, Incidencia, ObservacaoEPSS, Software, Vulnerabilidade


class CatalogoAurora(SimpleTestCase):
    def test_fontes_metricas_e_fotografias(self):
        dados = catalogo()
        avisos = dados["avisos"]
        self.assertEqual(len(avisos), 32)
        self.assertEqual(len({a["cve"] for a in avisos}), 32)
        self.assertEqual({a["cve"] for a in avisos if a["kev"]},
                         {"CVE-2021-42013", "CVE-2023-20198", "CVE-2024-3400"})
        self.assertEqual({a["epss_data"] for a in avisos}, {dados["epss_data"]})
        self.assertTrue(all(0 <= a["epss"] <= 1 and 0 <= a["percentil"] <= 1 for a in avisos))
        self.assertTrue(all(a["referencias"][0].startswith("https://") and a["cve"] in a["referencias"][1] for a in avisos))
        self.assertLess(min(a["cvss"] for a in avisos), 4)
        self.assertEqual(max(a["cvss"] for a in avisos), 10)
        self.assertGreaterEqual(len({a["categoria"] for a in avisos}), 6)
        for aviso in avisos:
            if aviso["cvss_versao"] == "3.1":
                self.assertEqual(CalculadoraCVSS31.calcular(aviso["cvss_vetor"]).score, aviso["cvss"])


class CenariosAurora(TestCase):
    def setUp(self):
        pasta = TemporaryDirectory(prefix="aurora-cenarios-")
        self.addCleanup(pasta.cleanup)
        self.config = override_settings(DATA_DIR=Path(pasta.name), SAURON_EXIGIR_ANCORA=False,
            CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
            STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                      "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
        self.config.enable()
        self.addCleanup(self.config.disable)

    def test_cenarios_sao_comparaveis_e_aplicam_correcoes_com_dupla_aprovacao(self):
        resultados = {}
        for cenario in ("conturbado", "controlado"):
            with self.subTest(cenario=cenario), transaction.atomic():
                cache.clear()
                call_command("seed_demo", cenario_aurora=cenario, stdout=StringIO())
                self.assertEqual(Ativo.objects.count(), 50)
                self.assertEqual(Software.objects.count(), 50)
                self.assertEqual(Vulnerabilidade.objects.count(), 32)
                self.assertEqual(Vulnerabilidade.objects.filter(kev=True).count(), 3)
                self.assertEqual(Incidencia.objects.count(), 264)
                esperadas = 32 if date.fromisoformat(catalogo()["epss_data"]) <= timezone.now().date() else 0
                self.assertEqual(ObservacaoEPSS.objects.count(), esperadas)
                self.assertFalse(Incidencia.objects.exclude(observacoes__contains="SIMULAÇÃO").exists())
                for chave, _, _, _, _, _, _, vulneravel, corrigido in PERFIS:
                    grupo = Ativo.objects.filter(atributos__cenario_aurora=cenario, softwares__nome__isnull=False,
                                                  incidencia__vulnerabilidade__cve_id__in=[a["cve"] for a in catalogo()["avisos"] if a["produto"] == chave]).distinct()
                    self.assertTrue(grupo.exists())
                    self.assertEqual(set(grupo.values_list("versao", flat=True)),
                                     {vulneravel, corrigido} if cenario == "controlado" else {vulneravel})
                corrigidas = Incidencia.objects.filter(status="CORRIGIDA")
                self.assertEqual(corrigidas.count(), 232 if cenario == "controlado" else 0)
                for i in corrigidas.filter(vulnerabilidade__cvss__gte=7):
                    self.assertTrue(i.evidencia.startswith("SIMULAÇÃO"))
                    self.assertNotEqual(i.solicitada_por_id, i.aprovada_por_id)
                    self.assertFalse(i.solicitada_por.has_usable_password())
                incidencia = Incidencia.objects.filter(status__in=("ABERTA", "TRATAMENTO")).first()
                visual = calcular_montecarlo({"n": 100, "modo_demonstracao": True,
                                               "incidencias_corrigidas": [incidencia.pk]})
                self.assertAlmostEqual(visual["superficie_visual"]["media_referencia"] * 1_000_000,
                                       visual["depois"]["media"])
                risco = calcular_risco_banco()
                resultados[cenario] = sum(risco["risco_efetivo"])
                transaction.set_rollback(True)
        self.assertGreater(resultados["conturbado"], resultados["controlado"])

    def test_selecao_web_epss_e_protecao_de_inventario_existente(self):
        usuario = get_user_model().objects.create_superuser("admin-cenario", "admin@example.org", "senha-ficticia")
        self.client.force_login(usuario)
        dispositivo = TOTPDevice.objects.create(user=usuario, name="teste", confirmed=True)
        sessao = self.client.session
        sessao["otp_device_id"] = dispositivo.persistent_id
        sessao["sauron_reauth_em"] = timezone.now().timestamp()
        sessao.save()
        self.assertContains(self.client.get("/"), "Aurora conturbada")
        self.assertContains(self.client.get("/"), "Aurora controlada")
        self.assertEqual(self.client.post("/demonstracao/empresa/", {"cenario": "controlado"}).status_code, 302)
        self.assertEqual(Ativo.objects.count(), 50)
        self.assertContains(self.client.get("/"), "CONTROLADO")
        pagina = self.client.get("/montecarlo/")
        self.assertEqual(pagina.status_code, 200)
        self.assertNotRegex(pagina.content.decode(), r'id="mc-modo-demo"\s+checked')
        hoje = timezone.now().date().isoformat()
        dados = {v.cve_id: {"epss": .2, "percentil": .8, "data": hoje, "modelo": ""}
                 for v in Vulnerabilidade.objects.all()}
        with patch("inventario.aplicacao.epss.EpssClient.buscar", return_value=dados):
            from inventario.aplicacao.epss import sincronizar_epss
            self.assertEqual(sincronizar_epss()["atualizadas"], 32)
        resultado = calcular_montecarlo({"n": 100})
        self.assertTrue(resultado["disponivel"])
        self.assertEqual(resultado["quantidade_incidencias"], 32)
        self.assertAlmostEqual(resultado["superficie_visual"]["media_referencia"] * 1_000_000,
                               resultado["depois"]["media"])
        incidencia = Incidencia.objects.filter(status="ABERTA").first()
        corrigido = calcular_montecarlo({"n": 100, "incidencias_corrigidas": [incidencia.pk]})
        self.assertEqual(resultado["antes"], corrigido["antes"])
        self.assertAlmostEqual(corrigido["superficie_visual"]["p95_referencia"] * 1_000_000,
                               corrigido["depois"]["P95"])
        self.assertEqual(self.client.post("/demonstracao/empresa/", {"cenario": "conturbado"}).status_code, 302)
        self.assertEqual(Ativo.objects.count(), 50)
