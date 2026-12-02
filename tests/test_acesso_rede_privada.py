import os
from pathlib import Path
import secrets
import subprocess
import sys

from django.test import SimpleTestCase


class AcessoRedePrivada(SimpleTestCase):
    def executar_configuracao(self, codigo="from sauron_web import settings", **alteracoes):
        ambiente = dict(os.environ)
        ambiente.update(
            SAURON_DEBUG="0",
            SAURON_SECRET_KEY=secrets.token_urlsafe(64),
            SAURON_AUDIT_HMAC_KEY=secrets.token_urlsafe(64),
            SAURON_ALLOWED_HOSTS="localhost,127.0.0.1,10.0.99.150",
            SAURON_CSRF_TRUSTED_ORIGINS="http://10.0.99.150:2280",
            SAURON_HTTP_REDE_PRIVADA="1",
            SAURON_SECURE_COOKIES="0",
            SAURON_SSL_REDIRECT="0",
            SAURON_HSTS_PRELOAD="0",
        )
        ambiente.update(alteracoes)
        return subprocess.run([sys.executable, "-c", codigo], cwd=Path(__file__).resolve().parents[1],
                              env=ambiente, capture_output=True, text=True, timeout=30)

    def test_host_privado_responde_e_aceita_csrf(self):
        codigo = """
import os
os.environ['DJANGO_SETTINGS_MODULE'] = 'sauron_web.settings'
import django
django.setup()
from django.http import HttpResponse
from django.urls import path
from django.views.decorators.csrf import ensure_csrf_cookie
from django.test import Client, override_settings
@ensure_csrf_cookie
def formulario(request):
    return HttpResponse(request.get_host())
urlpatterns = [path('formulario/', formulario)]
override_settings(ROOT_URLCONF='__main__', MIDDLEWARE=[
    'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware']).enable()
c = Client(enforce_csrf_checks=True, HTTP_HOST='10.0.99.150:2280')
r = c.get('/formulario/')
assert r.status_code == 200, r.status_code
token = c.cookies['csrftoken'].value
r = c.post('/formulario/', {'csrfmiddlewaretoken': token},
           HTTP_ORIGIN='http://10.0.99.150:2280')
assert r.status_code == 200, r.status_code
r = c.post('/formulario/', {'csrfmiddlewaretoken': token},
           HTTP_ORIGIN='http://10.0.99.151:2280')
assert r.status_code == 403, r.status_code
"""
        resultado = self.executar_configuracao(codigo)
        self.assertEqual(resultado.returncode, 0, resultado.stderr)

    def test_nao_habilita_host_publico_ou_coringa(self):
        for host in ("*", "exemplo.com", "8.8.8.8"):
            with self.subTest(host=host):
                resultado = self.executar_configuracao(SAURON_ALLOWED_HOSTS=host)
                self.assertNotEqual(resultado.returncode, 0)

    def test_nao_aceita_origem_alheia_ou_https_inconsistente(self):
        for origem in ("http://10.0.99.151:2280", "http://10.0.99.150:erro",
                       "https://10.0.99.150:2280", "http://10.0.99.150:2280/caminho"):
            with self.subTest(origem=origem):
                resultado = self.executar_configuracao(SAURON_CSRF_TRUSTED_ORIGINS=origem)
                self.assertNotEqual(resultado.returncode, 0)

    def test_nao_remove_protecao_https_por_padrao(self):
        resultado = self.executar_configuracao(SAURON_HTTP_REDE_PRIVADA="0")
        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn("Hosts externos exigem", resultado.stderr)

    def test_recusa_opcoes_de_transporte_conflitantes(self):
        for nome in ("SAURON_SECURE_COOKIES", "SAURON_SSL_REDIRECT"):
            with self.subTest(nome=nome):
                resultado = self.executar_configuracao(**{nome: "1"})
                self.assertNotEqual(resultado.returncode, 0)
