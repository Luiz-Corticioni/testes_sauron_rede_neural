from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import override_settings
from django.urls import reverse

from inventario.aplicacao.documentos import LEITURA as DOCUMENTOS
from inventario.infraestrutura.auditoria import registrar_evento, usar_usuario
from inventario.models import RegistroAuditoria
from .base import BancoTeste


class HistoricoImportacoesTeste(BancoTeste):
    def eventos(self):
        with usar_usuario(self.usuario):
            registrar_evento('IMPORTAR_SCANNER', 'RelatorioScanner', '17', {'achados': 3, 'ignorados': 1})
            registrar_evento('FALHA_SCANNER', 'ImportacaoScanner', 'lote', {'formato': 'trivy', 'etapa': 'previa'})
            registrar_evento('IMPORTAR_OBSERVACOES', 'ObservacaoImportada', 'lote',
                {'formato': 'wazuh', 'novos': 1, 'repetidos': 0, 'ignorados': 0})
            registrar_evento('FALHA_OBSERVACOES', 'ImportacaoObservacoes', 'lote', {'formato': 'wazuh'})
            registrar_evento('IMPORTAR_SCANNER', 'RelatorioScanner', 'invalido', {'achados': 0, 'ignorados': 0})

    def test_auditoria_exibe_eventos_sem_prometer_historico_completo(self):
        self.eventos()
        pagina = self.client.get(reverse('hub_historico_importacoes'))
        self.assertEqual(pagina.status_code, 200)
        self.assertContains(pagina, 'Histórico de importações · Alethion')
        self.assertEqual(pagina['Cache-Control'], 'no-store')
        self.assertContains(pagina, reverse('scanner_detalhe', args=[17]))
        self.assertContains(pagina, 'Falha de observações')
        self.assertContains(pagina, 'Identificador indisponível')
        self.assertContains(pagina, 'não é um histórico completo')
        self.assertEqual(self.client.post(reverse('hub_historico_importacoes')).status_code, 405)

    def test_exige_auditoria_e_filtra_por_permissao_de_fonte(self):
        self.eventos()
        usuario = get_user_model().objects.create_user('auditor-scanner')
        codigos = [p.split('.')[1] for p in DOCUMENTOS] + ['view_registroauditoria']
        usuario.user_permissions.add(*Permission.objects.filter(content_type__app_label='inventario', codename__in=codigos))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('hub_historico_importacoes'))
        self.assertContains(pagina, 'Scanner confirmado')
        self.assertContains(pagina, 'Falha de scanner')
        self.assertNotContains(pagina, 'Refazer prévia com arquivo')
        self.assertNotContains(pagina, 'wazuh')
        self.assertNotContains(pagina, 'Falha de observações')
        usuario.user_permissions.remove(Permission.objects.get(content_type__app_label='inventario', codename='view_registroauditoria'))
        self.assertEqual(self.client.get(reverse('hub_historico_importacoes')).status_code, 403)

    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
    def test_recuperacao_exige_novo_arquivo_e_respeita_configuracao(self):
        self.eventos()
        total_antes = RegistroAuditoria.objects.count()
        pagina = self.client.get(reverse('hub_historico_importacoes'))
        self.assertContains(pagina, reverse('scanner_importar'))
        self.assertContains(pagina, reverse('observacoes_importar'))
        self.assertContains(pagina, 'nenhum envio é repetido automaticamente')
        self.assertEqual(RegistroAuditoria.objects.count(), total_antes)
        with self.settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=False):
            pagina = self.client.get(reverse('hub_historico_importacoes'))
            self.assertNotContains(pagina, reverse('observacoes_importar'))
