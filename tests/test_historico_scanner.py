import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.urls import reverse
from django.utils import timezone

from inventario.aplicacao.documentos import LEITURA
from inventario.aplicacao.scanner import gravar, revisar
from inventario.models import Incidencia, RelatorioScanner
from .base import BancoTeste


class HistoricoScanner(BancoTeste):
    def criar(self, dia, grupos, ativo=None, escopo='prod', origem='trivy'):
        doc = {'SchemaVersion': 2, 'CreatedAt': f'2026-11-{dia:02d}T12:00:00Z', 'Results': grupos}
        return gravar((ativo or self.a).pk, escopo, origem, json.dumps(doc).encode(), self.usuario)[0]

    def grupo(self, alvo, itens):
        return {'Target': alvo, 'Class': 'os-pkgs', 'Type': 'alpine', 'Vulnerabilities': itens}

    def test_alvos_e_revisoes_preservam_procedencia_sem_alterar_incidencias(self):
        item = {'VulnerabilityID': 'CVE-2021-1111', 'PkgName': 'lib', 'InstalledVersion': '1'}
        a, b = self.grupo('a', [item]), self.grupo('b', [item])
        primeiro = self.criar(1, [a, b])
        segundo = self.criar(2, [a | {'Vulnerabilities': []}, b])
        terceiro = self.criar(3, [a | {'Vulnerabilities': []}, b | {'Vulnerabilities': []}])
        diferente = self.criar(4, [self.grupo('outro', [])])
        self.criar(5, [a, b], ativo=self.b)
        revisar(primeiro.pk, 0, 'INCONCLUSIVO', 'Confirmar componente', self.usuario)
        quantidade = Incidencia.objects.count()
        url = reverse('scanner_historico', args=[primeiro.pk, 0])
        resposta = self.client.get(url)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta['Cache-Control'], 'no-store')
        linhas = {linha['relatorio'].pk: linha for linha in resposta.context['linhas']}
        self.assertEqual(set(linhas), {primeiro.pk, segundo.pk, terceiro.pk, diferente.pk})
        self.assertEqual(linhas[segundo.pk]['estado'], 'Presente em parte dos alvos de referência')
        self.assertEqual(len(linhas[segundo.pk]['ausentes']), 1)
        self.assertEqual(linhas[terceiro.pk]['estado'], 'Não encontrado entre achados reconhecidos dos alvos de referência')
        self.assertEqual(linhas[diferente.pk]['estado'], 'Comparação de alvo indisponível')
        self.assertContains(resposta, 'Confirmar componente')
        self.assertContains(resposta, 'não comprova correção')
        self.assertEqual(Incidencia.objects.count(), quantidade)
        self.assertContains(self.client.get(reverse('scanner_detalhe', args=[primeiro.pk])), url)

    def test_revisoes_nao_sao_expostas_a_leitor_sem_permissao_de_escrita(self):
        item = {'VulnerabilityID': 'CVE-2021-1111', 'PkgName': 'lib', 'InstalledVersion': '1'}
        relatorio = self.criar(1, [self.grupo('a', [item])])
        revisar(relatorio.pk, 0, 'INCONCLUSIVO', 'Justificativa reservada', self.usuario)
        leitor = get_user_model().objects.create_user('leitor-historico')
        leitor.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario',
            codename__in=[p.split('.')[1] for p in LEITURA]))
        self.autenticar(leitor)
        resposta = self.client.get(reverse('scanner_historico', args=[relatorio.pk, 0]))
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, 'Justificativa reservada')
        self.assertContains(resposta, 'permissões adicionais')
        sem = get_user_model().objects.create_user('sem-historico')
        self.autenticar(sem)
        self.assertEqual(self.client.get(reverse('scanner_historico', args=[relatorio.pk, 0])).status_code, 403)

    def test_sem_grupos_nao_deduz_ausencia_e_limita_historico(self):
        item = {'VulnerabilityID': 'CVE-2021-1111', 'PkgName': 'lib', 'InstalledVersion': '1'}
        referencia = self.criar(1, [self.grupo('a', [item])])
        referencia.grupos_comparacao = []
        referencia.save(update_fields=['grupos_comparacao'])
        for i in range(51):
            RelatorioScanner.objects.create(ativo=self.a, escopo='prod', origem='trivy', formato='trivy',
                observado_em=timezone.now()+timedelta(seconds=i), sha256=f'{i:064x}', achados=[],
                importado_por=self.usuario, alvo_sha256=referencia.alvo_sha256)
        resposta = self.client.get(reverse('scanner_historico', args=[referencia.pk, 0]))
        self.assertTrue(resposta.context['limitado'])
        self.assertEqual(len(resposta.context['linhas']), 50)
        self.assertTrue(any(linha['relatorio'].pk == referencia.pk for linha in resposta.context['linhas']))
        self.assertTrue(all(linha['estado'] != 'Não encontrado entre achados reconhecidos dos alvos de referência' for linha in resposta.context['linhas']))
        self.assertEqual(self.client.get(reverse('scanner_historico', args=[referencia.pk, 99])).status_code, 404)
