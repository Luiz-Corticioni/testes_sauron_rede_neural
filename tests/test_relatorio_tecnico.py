import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client
from django.urls import reverse
from inventario.models import Incidencia, RegistroAuditoria
from .base import BancoTeste


class RelatorioTecnicoTeste(BancoTeste):
    def test_copia_reaberta_conserva_recorte_apos_alteracao_do_inventario(self):
        pagina = self.client.get(reverse('fila_decisoes'))
        self.assertContains(pagina, 'dados são consultados novamente no download')
        self.assertContains(pagina, 'conteúdo exportado não é guardado')
        anterior = self.client.post(reverse('exportar_tecnico'))
        self.assertContains(anterior, 'Servidor')
        self.assertContains(anterior, 'alterações simultâneas podem afetar as consultas')
        hash_anterior = RegistroAuditoria.objects.filter(acao='EXPORTAR_TECNICO').latest('id').detalhes['sha256']
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / 'relatorio.html'
            caminho.write_bytes(anterior.content)
            self.a.nome = 'Servidor atualizado'
            self.a.save()
            atual = self.client.post(reverse('exportar_tecnico'))
            copia = caminho.read_bytes()
        self.assertIn(b'Servidor atualizado', atual.content)
        self.assertNotIn(b'Servidor atualizado', copia)
        self.assertEqual(hashlib.sha256(copia).hexdigest(), hash_anterior)
        hash_atual = RegistroAuditoria.objects.filter(acao='EXPORTAR_TECNICO').latest('id').detalhes['sha256']
        self.assertEqual(hashlib.sha256(atual.content).hexdigest(), hash_atual)
        self.assertNotEqual(hash_anterior, hash_atual)

    def test_exportacao_explica_limite_e_quantidade_nao_exibida(self):
        with patch('inventario.aplicacao.relatorio_tecnico.LIMITE', 1):
            resposta = self.client.post(reverse('exportar_tecnico'))
        self.assertContains(resposta, 'Exibidos 1 de 2 registros não corrigidos (limite 1)')
        self.assertContains(resposta, 'exportação sem os filtros da tela')
        evento = RegistroAuditoria.objects.filter(acao='EXPORTAR_TECNICO').latest('id')
        self.assertEqual((evento.detalhes['exibidos'], evento.detalhes['total']), (1, 2))

    def test_exportacao_auditada_e_sem_mutacao(self):
        antes = list(Incidencia.objects.values_list("pk", "status"))
        resposta = self.client.post(reverse("exportar_tecnico"))
        self.assertContains(resposta, 'Alethion — relatório técnico de incidências')
        self.assertContains(resposta, self.i.pk)
        self.assertContains(resposta, "Ausência de sinal não comprova segurança")
        self.assertEqual(resposta["Cache-Control"], "no-store")
        self.assertEqual(antes, list(Incidencia.objects.values_list("pk", "status")))
        evento = RegistroAuditoria.objects.filter(acao="EXPORTAR_TECNICO").latest("id")
        self.assertEqual(evento.detalhes["sha256"], hashlib.sha256(resposta.content).hexdigest())

    def test_permissao_metodo_e_csrf(self):
        self.assertEqual(self.client.get(reverse("exportar_tecnico")).status_code, 405)
        cliente = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, cliente)
        self.assertEqual(cliente.post(reverse("exportar_tecnico")).status_code, 403)
        usuario = get_user_model().objects.create_user("leitor-relatorio")
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label="inventario",
            codename__in=["view_ativo", "view_vulnerabilidade", "view_incidencia"]))
        self.autenticar(usuario)
        self.assertEqual(self.client.post(reverse("exportar_tecnico")).status_code, 403)

    def test_escapa_conteudo_cadastrado(self):
        self.a.nome = '<img src=x onerror=alert(1)>'
        self.a.save()
        resposta = self.client.post(reverse("exportar_tecnico"))
        self.assertNotContains(resposta, '<img src=x onerror=alert(1)>')
        self.assertContains(resposta, '&lt;img src=x onerror=alert(1)&gt;')
