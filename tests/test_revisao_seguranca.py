
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import override_settings
from .base import BancoTeste


class SegurancaRevisada(BancoTeste):
    def test_busca_de_ativos_trata_sintaxe_sql_como_dado(self):
        normal = self.client.get('/api/v1/ativos/')
        self.assertEqual(normal.status_code, 200)
        total = normal.json()['total']
        self.assertGreater(total, 0)
        suspeito = self.client.get('/api/v1/ativos/', {'busca': "' OR 1=1 --"})
        self.assertEqual(suspeito.status_code, 200)
        self.assertEqual(suspeito.json()['total'], 0)
        ordem = self.client.get('/api/v1/ativos/', {'ordenar': 'nome; DROP TABLE inventario_ativo'})
        self.assertEqual(ordem.status_code, 422)
        self.assertEqual(self.client.get('/api/v1/ativos/').json()['total'], total)

    def test_guia_requer_login_e_mfa_no_middleware_global(self):
        self.assertEqual(self.client.get('/guia/').status_code, 200)
        sessao = self.client.session
        sessao.pop('otp_device_id', None)
        sessao.save()
        resposta = self.client.get('/guia/')
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.url.startswith('/mfa/'))
        self.client.logout()
        resposta = self.client.get('/guia/')
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.url.startswith('/entrar/'))

    def test_operador_que_confirma_correcao_precisa_mfa(self):
        operador = get_user_model().objects.create_user("operador-mfa")
        operador.user_permissions.add(Permission.objects.get(codename="change_incidencia"))
        self.client.force_login(operador)
        r = self.client.get(f"/incidencias/{self.i.pk}/editar/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/mfa/", r.url)

    @override_settings(SECURE_SSL_REDIRECT=True,
        SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
        SAURON_TRUSTED_PROXIES=["127.0.0.0/8"])
    def test_proto_falso_fora_do_proxy_nao_burla_redirect(self):
        self.client.logout()
        r = self.client.get("/entrar/", REMOTE_ADDR="198.51.100.9", HTTP_X_FORWARDED_PROTO="https")
        self.assertEqual(r.status_code, 301)
        r = self.client.get("/entrar/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_PROTO="https")
        self.assertEqual(r.status_code, 200)

    @override_settings(SECURE_SSL_REDIRECT=True,
        SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
        SAURON_TRUSTED_PROXIES=["172.30.251.2/32"])
    def test_proxy_compose_aceita_apenas_endereco_definido(self):
        self.client.logout()
        proxy = self.client.get("/entrar/", REMOTE_ADDR="172.30.251.2", HTTP_X_FORWARDED_PROTO="https")
        vizinho = self.client.get("/entrar/", REMOTE_ADDR="172.30.251.3", HTTP_X_FORWARDED_PROTO="https")
        self.assertEqual(proxy.status_code, 200)
        self.assertEqual(vizinho.status_code, 301)

    def test_csv_invalido_volta_com_erro_legivel(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        arquivo = SimpleUploadedFile("lote.csv", b"cabecalho,errado\n1,2\n", content_type="text/csv")
        r = self.client.post("/importar/", {"arquivo":arquivo, "aplicar":""})
        self.assertEqual(r.status_code, 200)
        self.assertIn("erros", r.context["resultado"])
        self.assertEqual(r.context["resultado"]["gravados"], 0)

