from unittest.mock import patch
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse
from django.utils import timezone

from inventario.aplicacao.tickets import registrar_verificacao
from inventario.models import RegistroAuditoria, TicketRemediacao, VerificacaoTicket
from .base import BancoTeste


class VerificacaoTicketTeste(BancoTeste):
    def setUp(self):
        super().setUp()
        self.ticket = TicketRemediacao.objects.create(incidencia=self.i, provedor='jira', estado='INCERTO',
                                                       solicitado_por=self.usuario)

    @patch('inventario.aplicacao.tickets.adaptador')
    def test_verificacao_e_declaracao_auditada_sem_envio_ou_mudanca_de_estado(self, adaptador):
        item = registrar_verificacao(self.ticket.pk, 'ENCONTRADO', 'ABC-123', 'Consulta manual', self.usuario)
        self.assertEqual(item.referencia, 'ABC-123')
        self.ticket.refresh_from_db()
        self.assertEqual((self.ticket.estado, self.ticket.referencia_externa), ('INCERTO', ''))
        adaptador.assert_not_called()
        evento = RegistroAuditoria.objects.get(acao='VERIFICAR_TICKET')
        self.assertEqual(evento.detalhes, {'verificacao': item.pk, 'resultado': 'ENCONTRADO'})

    def test_validacao_provedor_estado_e_rollback_de_auditoria(self):
        for resultado, referencia, justificativa in [('ENCONTRADO', 'http://senha', 'x'),
                ('NAO_ENCONTRADO', 'ABC-1', 'x'), ('INCONCLUSIVO', '', ''), ('INVÁLIDO', '', 'x')]:
            with self.subTest(resultado=resultado), self.assertRaises(ValidationError):
                registrar_verificacao(self.ticket.pk, resultado, referencia, justificativa, self.usuario)
        with patch('inventario.aplicacao.tickets.registrar_evento', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                registrar_verificacao(self.ticket.pk, 'INCONCLUSIVO', '', 'Consulta manual', self.usuario)
        self.assertFalse(VerificacaoTicket.objects.exists())
        self.ticket.estado = 'ENVIANDO'
        self.ticket.save(update_fields=['estado'])
        with self.assertRaises(ValidationError):
            registrar_verificacao(self.ticket.pk, 'NAO_ENCONTRADO', '', 'Consulta', self.usuario)
        with self.assertRaises(PermissionDenied):
            registrar_verificacao(self.ticket.pk, 'INCONCLUSIVO', '', 'Consulta', get_user_model().objects.create_user('sem-ticket'))

    def test_interface_exige_confirmacao_restringe_acesso_e_escapa_texto(self):
        url = reverse('verificar_ticket', args=[self.ticket.pk])
        self.assertContains(self.client.get(reverse('ticket_remediacao', args=[self.i.pk])), url)
        dados = {'resultado': 'NAO_ENCONTRADO', 'referencia': '', 'justificativa': '<script>teste</script>'}
        self.assertEqual(self.client.post(url, dados).status_code, 200)
        self.assertFalse(VerificacaoTicket.objects.exists())
        self.assertEqual(self.client.post(url, dados | {'confirmar': 'on'}).status_code, 302)
        resposta = self.client.get(url)
        self.assertEqual(resposta['Cache-Control'], 'no-store')
        self.assertNotContains(resposta, '<script>teste</script>')
        self.assertContains(resposta, '&lt;script&gt;teste&lt;/script&gt;', html=False)
        self.autenticar(get_user_model().objects.create_user('sem-acesso-ticket'))
        self.assertEqual(self.client.get(url).status_code, 403)

    @patch('inventario.aplicacao.tickets.adaptador')
    def test_tela_mostra_ultima_verificacao_e_sinaliza_envio_prolongado(self, adaptador):
        registrar_verificacao(self.ticket.pk, 'NAO_ENCONTRADO', '', 'Consulta inicial', self.usuario)
        registrar_verificacao(self.ticket.pk, 'INCONCLUSIVO', '', 'Consulta posterior', self.usuario)
        url = reverse('ticket_remediacao', args=[self.i.pk])
        pagina = self.client.get(url)
        self.assertContains(pagina, 'Última verificação declarada: Consulta inconclusiva')
        self.assertNotContains(pagina, 'Última verificação declarada: Não encontrado na consulta')
        TicketRemediacao.objects.filter(pk=self.ticket.pk).update(estado='ENVIANDO',
            atualizado_em=timezone.now()-timedelta(minutes=6))
        pagina = self.client.get(url)
        self.assertContains(pagina, 'Envio sem atualização há pelo menos cinco minutos')
        self.assertContains(pagina, 'o tempo não comprova que o envio terminou ou falhou')
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.estado, 'ENVIANDO')
        TicketRemediacao.objects.filter(pk=self.ticket.pk).update(atualizado_em=timezone.now())
        self.assertNotContains(self.client.get(url), 'Envio sem atualização há pelo menos cinco minutos')
        adaptador.assert_not_called()

    @patch('inventario.aplicacao.tickets.adaptador')
    def test_verificacao_prolongada_nao_altera_estado_nem_reenvia(self, adaptador):
        TicketRemediacao.objects.filter(pk=self.ticket.pk).update(estado='ENVIANDO',
            atualizado_em=timezone.now()-timedelta(minutes=6))
        url = reverse('verificar_ticket', args=[self.ticket.pk])
        pagina = self.client.get(url)
        self.assertContains(pagina, 'O processo pode ainda estar ativo')
        dados = {'resultado': 'ENCONTRADO', 'referencia': 'ABC-123',
                 'justificativa': 'Consulta manual no destino', 'confirmar': 'on'}
        self.assertEqual(self.client.post(url, dados).status_code, 302)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.estado, 'ENVIANDO')
        self.assertEqual(self.ticket.referencia_externa, '')
        self.assertEqual(self.ticket.verificacoes.get().referencia, 'ABC-123')
        self.assertTrue(RegistroAuditoria.objects.filter(acao='VERIFICAR_TICKET').exists())
        adaptador.assert_not_called()
