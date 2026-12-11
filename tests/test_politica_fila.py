from unittest.mock import patch
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import connection
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from inventario.aplicacao.fila_decisoes import consultar_fila
from inventario.aplicacao.politica_fila import publicar, vigente
from inventario.models import Incidencia, ObservacaoEPSS, PoliticaFila, RegistroAuditoria, Vulnerabilidade
from .base import BancoTeste, BancoTesteComBackup


@override_settings(SAURON_FILA_EPSS_LIMIAR=0.5, SAURON_FILA_CVSS_LIMIAR=9)
class PoliticaFilaTeste(BancoTeste):
    def test_revisao_altera_limiares_e_relatorio_mostra_mesma_versao(self):
        hoje = timezone.now().date()
        observacao = ObservacaoEPSS.objects.create(cve_id=self.v.cve_id, data=hoje, epss=.8, percentil=.9, assinatura='a' * 64)
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(kev=False, cvss=5, epss=.8, epss_data=hoje, epss_observacao=observacao)
        Incidencia.objects.filter(pk=self.i.pk).update(prazo_correcao=None)
        self.assertEqual(vigente()['base'], 'ambiente')
        self.assertEqual(consultar_fila().get(pk=self.i.pk).ordem_fila, 5)
        dados = {'limiar_epss': .9, 'limiar_cvss': 4, 'justificativa': 'Capacidade operacional', 'base': 'ambiente'}
        antes = Incidencia.objects.get(pk=self.i.pk).status
        resposta = self.client.post(reverse('politica_fila'), dados)
        self.assertEqual(resposta.status_code, 302)
        politica = PoliticaFila.objects.get()
        self.assertEqual(consultar_fila().get(pk=self.i.pk).ordem_fila, 6)
        pagina = self.client.get(reverse('fila_decisoes'))
        self.assertContains(pagina, f'revisão de limiares #{politica.pk}')
        self.assertEqual(pagina.context['limiar_epss'], .9)
        relatorio = self.client.post(reverse('exportar_tecnico'))
        self.assertContains(relatorio, f'revisão de limiares #{politica.pk}')
        self.assertEqual(Incidencia.objects.get(pk=self.i.pk).status, antes)
        self.assertTrue(RegistroAuditoria.objects.filter(acao='CONFIGURAR_FILA', entidade_id=str(politica.pk)).exists())

    def test_edicao_desatualizada_invalida_e_falha_auditoria_nao_gravam(self):
        primeira = publicar(self.usuario, .6, 8, 'Primeira', 'ambiente')
        with self.assertRaisesMessage(ValidationError, 'mudou'):
            publicar(self.usuario, .7, 7, 'Concorrente', 'ambiente')
        for epss, cvss, texto in [(float('nan'), 7, 'Teste'), (.5, 11, 'Teste'), (.5, 7, ' ')]:
            with self.subTest(epss=epss, cvss=cvss), self.assertRaises(ValidationError):
                publicar(self.usuario, epss, cvss, texto, str(primeira.pk))
        with patch('inventario.aplicacao.politica_fila.registrar_evento', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                publicar(self.usuario, .7, 7, 'Teste', str(primeira.pk))
        self.assertEqual(PoliticaFila.objects.count(), 1)
        self.assertEqual(vigente()['id'], primeira.pk)

    def test_permissoes_grupos_csrf_e_regras_desconhecidas(self):
        call_command('configurar_grupos', verbosity=0)
        gerente = Group.objects.get(name='Gerentes')
        operador = Group.objects.get(name='Operadores')
        self.assertTrue(gerente.permissions.filter(codename='configurar_politica_fila').exists())
        self.assertFalse(operador.permissions.filter(codename='configurar_politica_fila').exists())
        usuario = get_user_model().objects.create_user('operador-politica')
        usuario.groups.add(operador)
        self.autenticar(usuario)
        self.assertEqual(self.client.get(reverse('politica_fila')).status_code, 403)
        with self.assertRaises(PermissionDenied):
            publicar(usuario, .5, 9, 'Sem acesso', 'ambiente')
        cliente = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, cliente)
        self.assertEqual(cliente.post(reverse('politica_fila'), {}).status_code, 403)
        self.autenticar(self.usuario)
        primeira = publicar(self.usuario, .5, 9, 'Teste', 'ambiente')
        PoliticaFila.objects.filter(pk=primeira.pk).update(regras_versao='nao-suportada')
        self.assertEqual(self.client.get(reverse('fila_decisoes')).status_code, 503)
        self.assertEqual(self.client.post(reverse('exportar_tecnico')).status_code, 400)

    def test_politica_corrompida_nao_produz_priorizacao(self):
        politica = publicar(self.usuario, .5, 9, 'Teste', 'ambiente')
        PoliticaFila.objects.filter(pk=politica.pk).update(limiar_epss=2)
        self.assertEqual(self.client.get(reverse('fila_decisoes')).status_code, 503)
        self.assertEqual(self.client.post(reverse('exportar_tecnico')).status_code, 400)

    def test_limiares_da_versao_anterior_permanecem_com_regras_atuais(self):
        anterior = publicar(self.usuario, .7, 8, 'Política anterior', 'ambiente')
        PoliticaFila.objects.filter(pk=anterior.pk).update(regras_versao='sauron.fila/1')
        atual = vigente()
        self.assertEqual((atual['id'], atual['limiar_epss'], atual['limiar_cvss']), (anterior.pk, .7, 8))
        self.assertEqual((atual['regras_versao'], atual['versao_limiares']), ('sauron.fila/2', 'sauron.fila/1'))
        pagina = self.client.get(reverse('politica_fila'))
        self.assertContains(pagina, 'sauron.fila/2')
        self.assertContains(pagina, 'sauron.fila/1')
        self.assertEqual(PoliticaFila.objects.get(pk=anterior.pk).regras_versao, 'sauron.fila/1')
        nova = publicar(self.usuario, .6, 7, 'Atualização', str(anterior.pk))
        self.assertEqual(nova.regras_versao, 'sauron.fila/2')


@skipUnless(connection.vendor == 'postgresql', 'Exige PostgreSQL descartável para concorrência real.')
class ConcorrenciaPolitica(BancoTesteComBackup):
    def test_duas_publicacoes_da_mesma_base_nao_sobrescrevem(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import close_old_connections, connections
        espera = Barrier(2)

        def tentativa(valor):
            close_old_connections()
            try:
                usuario = get_user_model().objects.get(pk=self.usuario.pk)
                espera.wait(timeout=10)
                try:
                    publicar(usuario, valor, 8, 'Ensaio concorrente', 'ambiente')
                    return 'publicada'
                except ValidationError:
                    return 'conflito'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(tentativa, (.6, .7)))
        self.assertEqual(sorted(resultados), ['conflito', 'publicada'])
        self.assertEqual(PoliticaFila.objects.count(), 1)
