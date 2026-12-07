from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import override_settings
from django.urls import reverse

from .base import BancoTeste


class CatalogoHubTeste(BancoTeste):
    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=False,
        SAURON_TICKETS_JIRA_ENABLED=False, SAURON_TICKETS_GLPI_ENABLED=True)
    def test_estados_sao_configuracao_e_links_apontam_para_areas_reais(self):
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertEqual(pagina.status_code, 200)
        self.assertEqual(pagina['Cache-Control'], 'no-store')
        self.assertContains(pagina, 'Importação offline desativada')
        self.assertContains(pagina, 'Habilitado na configuração')
        self.assertContains(pagina, 'não comprova credenciais válidas')
        self.assertContains(pagina, reverse('scanner_importar'))
        self.assertContains(pagina, reverse('grafo_relacoes'))
        self.assertEqual(self.client.post(reverse('hub_catalogo')).status_code, 405)

    def test_permissoes_escondem_areas_e_estados_de_integracao(self):
        usuario = get_user_model().objects.create_user('leitor-hub')
        usuario.user_permissions.add(Permission.objects.get(content_type__app_label='inventario', codename='view_ativo'))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertContains(pagina, reverse('ativos'))
        self.assertNotContains(pagina, 'Jira')
        self.assertNotContains(pagina, 'Wazuh')
        self.assertNotContains(pagina, reverse('scanner_importar'))
        self.assertNotContains(pagina, reverse('grafo_relacoes'))

    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
    def test_mostra_habilitacao_sem_inferir_conectividade(self):
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertContains(pagina, 'Importação offline habilitada')
        self.assertContains(pagina, 'não comprova conexão nem homologação externa')
