from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from inventario.aplicacao.investigacoes import abrir, registrar
from inventario.models import Incidencia, Investigacao, RegistroAuditoria, RegistroInvestigacao
from .base import BancoTeste


class InvestigacoesTeste(BancoTeste):
    def test_contexto_leva_ao_ativo_e_a_fila_exata_sem_alterar_incidencia(self):
        url = reverse('investigacoes_lista', args=[self.i.pk])
        antes = Incidencia.objects.get(pk=self.i.pk).status
        pagina = self.client.get(url)
        self.assertContains(pagina, reverse('detalhe_ativo', args=[self.a.pk]))
        self.assertContains(pagina, reverse('fila_decisoes') + '?incidencia=' + self.i.pk)
        self.assertContains(pagina, 'um resultado vazio não comprova')
        self.assertContains(pagina, 'Outros filtros anteriores, como serviço, não são preservados')
        fila = self.client.get(reverse('fila_decisoes'), {'incidencia': self.i.pk})
        self.assertEqual([item['incidencia'].pk for item in fila.context['itens']], [self.i.pk])
        self.assertEqual(Incidencia.objects.get(pk=self.i.pk).status, antes)

    def test_fluxo_web_registra_autoria_e_nao_altera_incidencia(self):
        antes = Incidencia.objects.get(pk=self.i.pk).status
        fila = self.client.get(reverse('fila_decisoes'))
        self.assertContains(fila, reverse('investigacoes_lista', args=[self.i.pk]))
        resposta = self.client.post(reverse('investigacao_criar', args=[self.i.pk]), {'titulo': 'Analisar CVE'})
        self.assertEqual(resposta.status_code, 302)
        investigacao = Investigacao.objects.get()
        url = reverse('investigacao_registrar', args=[investigacao.pk])
        self.assertEqual(self.client.post(url, {'tipo': 'HIPOTESE', 'descricao': '<script>alert(1)</script>'}).status_code, 302)
        detalhe = self.client.get(reverse('investigacao_detalhe', args=[investigacao.pk]))
        self.assertContains(detalhe, '&lt;script&gt;alert(1)&lt;/script&gt;', html=False)
        self.assertEqual(RegistroInvestigacao.objects.get().autor, self.usuario)
        self.assertEqual(Incidencia.objects.get(pk=self.i.pk).status, antes)
        self.assertTrue(RegistroAuditoria.objects.filter(acao='ABRIR_INVESTIGACAO').exists())
        self.assertTrue(RegistroAuditoria.objects.filter(acao='REGISTRAR_INVESTIGACAO').exists())

    def test_validacao_e_auditoria_atomica(self):
        with self.assertRaises(ValidationError):
            abrir(self.usuario, self.i.pk, '   ')
        investigacao = abrir(self.usuario, self.i.pk, 'Análise')
        for tipo, descricao in [('INVALIDA', 'teste'), ('HIPOTESE', ' ')]:
            with self.subTest(tipo=tipo), self.assertRaises(ValidationError):
                registrar(self.usuario, investigacao.pk, tipo, descricao)
        with patch('inventario.aplicacao.investigacoes.registrar_evento', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                registrar(self.usuario, investigacao.pk, 'ANALISE', 'Exemplo')
        self.assertFalse(RegistroInvestigacao.objects.exists())

    def test_permissoes_e_csrf(self):
        call_command('configurar_grupos', verbosity=0)
        operador = Group.objects.get(name='Operadores')
        self.assertTrue(operador.permissions.filter(codename='add_registroinvestigacao').exists())
        usuario = get_user_model().objects.create_user('sem-investigacao')
        self.autenticar(usuario)
        self.assertEqual(self.client.get(reverse('investigacoes_lista', args=[self.i.pk])).status_code, 403)
        with self.assertRaises(PermissionDenied):
            abrir(usuario, self.i.pk, 'Sem autorização')
        cliente = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, cliente)
        self.assertEqual(cliente.post(reverse('investigacao_criar', args=[self.i.pk]), {'titulo': 'Teste'}).status_code, 403)

    def test_paginacao_permite_ver_registros_mais_recentes(self):
        investigacao = abrir(self.usuario, self.i.pk, 'Análise')
        RegistroInvestigacao.objects.bulk_create([
            RegistroInvestigacao(investigacao=investigacao, tipo='ANALISE', descricao=f'Registro {i}', autor=self.usuario)
            for i in range(51)
        ])
        url = reverse('investigacao_detalhe', args=[investigacao.pk])
        self.assertContains(self.client.get(url + '?page=2'), 'Registro 50')

    def test_operador_registra_e_auditor_apenas_consulta(self):
        call_command('configurar_grupos', verbosity=0)
        operador = get_user_model().objects.create_user('operador-investigacao')
        operador.groups.add(Group.objects.get(name='Operadores'))
        self.autenticar(operador)
        resposta = self.client.post(reverse('investigacao_criar', args=[self.i.pk]), {'titulo': 'Verificar evidência'})
        self.assertEqual(resposta.status_code, 302)
        investigacao = Investigacao.objects.get()
        url = reverse('investigacao_registrar', args=[investigacao.pk])
        self.assertEqual(self.client.post(url, {'tipo': 'EVIDENCIA', 'descricao': 'Referência 1'}).status_code, 302)
        auditor = get_user_model().objects.create_user('auditor-investigacao')
        auditor.groups.add(Group.objects.get(name='Auditores'))
        self.autenticar(auditor)
        self.assertContains(self.client.get(reverse('investigacao_detalhe', args=[investigacao.pk])), 'Referência 1')
        self.assertEqual(self.client.post(url, {'tipo': 'ANALISE', 'descricao': 'Sem permissão'}).status_code, 403)
