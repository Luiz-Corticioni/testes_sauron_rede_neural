import json

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.urls import reverse

from inventario.aplicacao.contexto_achado_scanner import associar_candidatos
from inventario.aplicacao.scanner import gravar
from inventario.models import Incidencia
from .base import BancoTeste


class ContextoAchadoScannerTeste(BancoTeste):
    def relatorio(self, ativo):
        doc = {'SchemaVersion': 2, 'CreatedAt': '2026-11-01T12:00:00Z', 'Results': [
            {'Target': 'lab', 'Class': 'os-pkgs', 'Type': 'alpine', 'Vulnerabilities': [
                {'VulnerabilityID': 'CVE-2021-44228', 'PkgName': 'pacote-nao-verificado', 'InstalledVersion': '0.1'}]}]}
        return gravar(ativo.pk, 'escopo', 'origem', json.dumps(doc).encode(), self.usuario)[0]

    def test_candidata_por_ativo_e_cve_sem_mudar_incidencia(self):
        relatorio = self.relatorio(self.a)
        antes = Incidencia.objects.get(pk=self.i.pk).status
        pagina = self.client.get(reverse('scanner_detalhe', args=[relatorio.pk]))
        self.assertContains(pagina, reverse('investigacoes_lista', args=[self.i.pk]))
        self.assertContains(pagina, self.i.pk)
        self.assertContains(pagina, self.i.get_status_display())
        self.assertContains(pagina, 'Não confirma que pacote ou versão correspondem')
        self.assertEqual(Incidencia.objects.get(pk=self.i.pk).status, antes)

    def test_outro_ativo_nao_herda_candidato_e_permissao_e_obrigatoria(self):
        relatorio = self.relatorio(self.b)
        pagina = self.client.get(reverse('scanner_detalhe', args=[relatorio.pk]))
        self.assertContains(pagina, 'Sem correspondência por ativo e CVE')
        self.assertNotContains(pagina, self.i.pk)
        usuario = get_user_model().objects.create_user('sem-contexto')
        self.autenticar(usuario)
        self.assertEqual(self.client.get(reverse('scanner_detalhe', args=[relatorio.pk])).status_code, 403)
        with self.assertRaises(PermissionDenied):
            associar_candidatos(usuario, relatorio, [{'cve': 'CVE-2021-44228'}])
