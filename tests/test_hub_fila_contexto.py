from django.urls import reverse

from inventario.models import Incidencia
from .base import BancoTeste
from .test_contexto_achado_scanner import ContextoAchadoScannerTeste


class FilaContextoHubTeste(BancoTeste):
    def test_filtro_exato_distingue_identificadores_semelhantes(self):
        Incidencia.objects.create(id=self.i.pk + '1', ativo=self.b, vulnerabilidade=self.v)
        resposta = self.client.get(reverse('fila_decisoes'), {'incidencia': self.i.pk})
        self.assertEqual([item['incidencia'].pk for item in resposta.context['itens']], [self.i.pk])
        self.assertContains(resposta, 'seleção é exata')
        self.assertContains(resposta, 'name="incidencia" value="' + self.i.pk + '"')
        self.assertIn('incidencia=', resposta.context['parametros'])

    def test_filtro_invalido_ou_corrigido_nao_significa_ausencia(self):
        Incidencia.objects.filter(pk=self.i.pk).update(status='CORRIGIDA')
        resposta = self.client.get(reverse('fila_decisoes'), {'incidencia': self.i.pk})
        self.assertEqual(resposta.context['pagina'].paginator.count, 0)
        self.assertContains(resposta, 'não comprovam ausência da incidência')
        resposta = self.client.get(reverse('fila_decisoes') + '?incidencia=a&incidencia=b')
        self.assertTrue(resposta.context['incidencia_invalida'])
        self.assertEqual(resposta.context['pagina'].paginator.count, 0)
        resposta = self.client.get(reverse('fila_decisoes'), {'incidencia': 'x' * 31})
        self.assertTrue(resposta.context['incidencia_invalida'])
        self.assertEqual(resposta.context['pagina'].paginator.count, 0)


class ScannerFilaHubTeste(ContextoAchadoScannerTeste):
    def test_revisao_oferece_link_exato_para_fila(self):
        relatorio = self.relatorio(self.a)
        resposta = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]))
        self.assertContains(resposta, reverse('fila_decisoes') + '?incidencia=' + self.i.pk)
        fila = self.client.get(reverse('fila_decisoes'), {'incidencia': self.i.pk})
        self.assertEqual([item['incidencia'].pk for item in fila.context['itens']], [self.i.pk])
