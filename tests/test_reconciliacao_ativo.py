import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from inventario.aplicacao.observacoes import importar
from inventario.aplicacao.reconciliacao_ativo import candidatos, registrar
from inventario.aplicacao.retencao_observacoes import aplicar_retencao
from inventario.models import (Incidencia, MembroPerimetro, ObservacaoImportada, PerimetroRelacoes,
    ReconciliacaoObservacao, RegistroAuditoria, RelacaoAtivos, ServicoNegocio)
from .base import BancoTeste


@override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
class ReconciliacaoAtivo(BancoTeste):
    def alerta(self, identificador, fonte='wazuh-local', agente='001', idade=1):
        agora = timezone.now()
        doc = {'timestamp': (agora-timedelta(days=idade)).isoformat(), 'id': identificador,
               'rule': {'id': '100001', 'level': 7}, 'agent': {'id': agente}}
        importar('wazuh', json.dumps(doc).encode(), fonte, '1', agora.isoformat(), 'MEDIA', self.usuario)
        return ObservacaoImportada.objects.latest('pk')

    def test_confirmacao_e_rejeicao_sao_decisoes_humanas_sem_mutacao(self):
        primeiro = self.alerta('evento.1')
        segundo = self.alerta('evento.2')
        outro = self.alerta('evento.3', fonte='outra-fonte')
        antes_inc, antes_rel, estado_ativo = Incidencia.objects.count(), RelacaoAtivos.objects.count(), self.a.atualizado_em
        confirmada = registrar(primeiro.pk, self.a.pk, 'CONFIRMADA', 'Inventário do agente conferido', self.usuario)
        rejeitada = registrar(primeiro.pk, self.b.pk, 'REJEITADA', 'Identificador pertence a outra máquina', self.usuario)
        self.assertEqual({x.pk for x in candidatos(segundo, self.usuario)}, {confirmada.pk, rejeitada.pk})
        self.assertFalse(candidatos(outro, self.usuario).exists())
        self.assertEqual(Incidencia.objects.count(), antes_inc)
        self.assertEqual(RelacaoAtivos.objects.count(), antes_rel)
        self.a.refresh_from_db()
        self.assertEqual(self.a.atualizado_em, estado_ativo)
        self.assertTrue(RegistroAuditoria.objects.filter(acao='RECONCILIAR_OBSERVACAO', usuario=self.usuario).exists())

    def test_interface_e_permissoes(self):
        obs = self.alerta('evento.1')
        url = reverse('reconciliar_observacao', args=[obs.pk])
        self.assertContains(self.client.get(reverse('observacao_detalhe', args=[obs.pk])), url)
        dados = {'ativo_id': self.a.pk, 'resultado': 'CONFIRMADA', 'justificativa': 'Evidência revisada'}
        self.assertEqual(self.client.post(url, dados).status_code, 302)
        pagina = self.client.get(url)
        self.assertEqual(pagina['Cache-Control'], 'no-store')
        self.assertContains(pagina, 'Evidência revisada')
        self.assertContains(pagina, 'não altera o inventário')
        sem = get_user_model().objects.create_user('leitor-incompleto')
        sem.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario',
            codename__in=['view_observacaoimportada', 'view_revisaoobservacao', 'add_revisaoobservacao']))
        self.autenticar(sem)
        self.assertEqual(self.client.get(url).status_code, 403)
        cliente = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, cliente)
        self.assertEqual(cliente.post(url, dados).status_code, 403)
        self.assertEqual(ReconciliacaoObservacao.objects.count(), 1)

    def test_pistas_de_ativos_distintos_e_rejeicao_posterior(self):
        primeira = self.alerta('agente.evento.1')
        segunda = self.alerta('agente.evento.2')
        registrar(primeira.pk, self.a.pk, 'CONFIRMADA', 'Primeira verificação', self.usuario)
        registrar(segunda.pk, self.b.pk, 'CONFIRMADA', 'Segunda verificação', self.usuario)
        url = reverse('reconciliar_observacao', args=[primeira.pk])
        pagina = self.client.get(url)
        self.assertContains(pagina, 'Há confirmações recentes para ativos diferentes')
        self.assertContains(pagina, 'observada em')
        self.assertContains(pagina, 'pode ter sido reutilizado')
        registrar(segunda.pk, self.b.pk, 'REJEITADA', 'Revisão da segunda associação', self.usuario)
        pagina = self.client.get(url)
        self.assertNotContains(pagina, 'Há confirmações recentes para ativos diferentes')
        self.assertContains(pagina, 'Revisão da segunda associação')

    def test_pistas_truncadas_nao_insinuam_ausencia_de_outras_decisoes(self):
        primeira = self.alerta('agente.antigo.1')
        segunda = self.alerta('agente.antigo.2')
        registrar(primeira.pk, self.a.pk, 'CONFIRMADA', 'Primeiro ativo', self.usuario)
        registrar(segunda.pk, self.b.pk, 'CONFIRMADA', 'Segundo ativo', self.usuario)
        ReconciliacaoObservacao.objects.bulk_create([ReconciliacaoObservacao(observacao=primeira, ativo=self.a,
            resultado='REJEITADA', justificativa='Revisão recente', autor=self.usuario) for _ in range(20)])
        pagina = self.client.get(reverse('reconciliar_observacao', args=[primeira.pk]))
        self.assertNotContains(pagina, 'Há confirmações recentes para ativos diferentes')
        self.assertContains(pagina, 'outras pistas podem existir')
        self.assertEqual(len(pagina.context['anteriores']), 20)

    def test_pistas_nao_misturam_fontes_ou_agentes_distintos(self):
        alvo = self.alerta('agente.alvo', fonte='fonte-a', agente='001')
        outra_fonte = self.alerta('agente.outra-fonte', fonte='fonte-b', agente='001')
        outro_agente = self.alerta('agente.outro', fonte='fonte-a', agente='002')
        registrar(alvo.pk, self.a.pk, 'CONFIRMADA', 'Fonte e agente originais', self.usuario)
        registrar(outra_fonte.pk, self.b.pk, 'CONFIRMADA', 'Fonte diferente', self.usuario)
        registrar(outro_agente.pk, self.b.pk, 'CONFIRMADA', 'Agente diferente', self.usuario)
        pagina = self.client.get(reverse('reconciliar_observacao', args=[alvo.pk]))
        self.assertNotContains(pagina, 'Há confirmações recentes para ativos diferentes')
        self.assertNotContains(pagina, 'Fonte diferente')
        self.assertNotContains(pagina, 'Agente diferente')
        self.assertEqual(len(pagina.context['anteriores']), 1)

    def test_detalhe_adverte_multiplas_confirmacoes_da_mesma_observacao(self):
        obs = self.alerta('agente.mesma-observacao')
        registrar(obs.pk, self.a.pk, 'CONFIRMADA', 'Primeiro ativo', self.usuario)
        registrar(obs.pk, self.b.pk, 'CONFIRMADA', 'Segundo ativo', self.usuario)
        url = reverse('observacao_detalhe', args=[obs.pk])
        pagina = self.client.get(url)
        self.assertContains(pagina, 'Esta observação tem confirmações para mais de um ativo exibido')
        registrar(obs.pk, self.b.pk, 'REJEITADA', 'Revisão posterior', self.usuario)
        self.assertNotContains(self.client.get(url), 'Esta observação tem confirmações para mais de um ativo exibido')

    def test_recusa_alerta_antigo_ativo_inativo_e_dados_invalidos(self):
        obs = self.alerta('evento.1')
        antiga = self.alerta('evento.2', idade=91)
        with self.assertRaisesMessage(ValidationError, 'últimos 90 dias'):
            registrar(antiga.pk, self.a.pk, 'CONFIRMADA', 'Teste', self.usuario)
        self.a.status = 'INATIVO'
        self.a.save()
        with self.assertRaises(ValidationError):
            registrar(obs.pk, self.a.pk, 'CONFIRMADA', 'Teste', self.usuario)
        for resultado, justificativa in [('OUTRO', 'Teste'), ('REJEITADA', '  ')]:
            with self.subTest(resultado=resultado), self.assertRaises(ValidationError):
                registrar(obs.pk, self.a.pk, resultado, justificativa, self.usuario)
        self.assertFalse(ReconciliacaoObservacao.objects.exists())

    def test_limite_de_historico_e_tipo_de_observacao(self):
        obs = self.alerta('evento.1')
        ReconciliacaoObservacao.objects.bulk_create([ReconciliacaoObservacao(observacao=obs, ativo=self.a,
            resultado='REJEITADA', justificativa='Teste', autor=self.usuario)
            for _ in range(21)])
        pagina = self.client.get(reverse('reconciliar_observacao', args=[obs.pk]))
        self.assertContains(pagina, 'somente as 20 decisões mais recentes')
        self.assertEqual(len(pagina.context['anteriores']), 20)
        ObservacaoImportada.objects.filter(pk=obs.pk).update(tipo='ACHADO')
        with self.assertRaisesMessage(ValidationError, 'alerta Wazuh'):
            registrar(obs.pk, self.a.pk, 'CONFIRMADA', 'Teste', self.usuario)

    def test_retencao_remove_decisoes_vencidas_e_revalida_permissao(self):
        obs = self.alerta('evento.1')
        decisao = registrar(obs.pk, self.a.pk, 'CONFIRMADA', 'Teste de retenção', self.usuario)
        ReconciliacaoObservacao.objects.filter(pk=decisao.pk).update(criada_em=timezone.now()-timedelta(days=91))
        resultado = aplicar_retencao()
        self.assertEqual(resultado['reconciliacoes_eliminadas'], 1)
        self.assertFalse(ReconciliacaoObservacao.objects.exists())
        ObservacaoImportada.objects.filter(pk=obs.pk).update(recebido_em=timezone.now()-timedelta(days=91))
        with self.assertRaisesMessage(ValidationError, 'fora da retenção'):
            registrar(obs.pk, self.a.pk, 'CONFIRMADA', 'Teste', self.usuario)
        ObservacaoImportada.objects.filter(pk=obs.pk).update(recebido_em=timezone.now())
        with patch('inventario.aplicacao.reconciliacao_ativo.travar_escrita',
                   side_effect=lambda: get_user_model().objects.filter(pk=self.usuario.pk).update(is_active=False)):
            with self.assertRaises(PermissionDenied):
                registrar(obs.pk, self.a.pk, 'CONFIRMADA', 'Teste', self.usuario)

    def test_falha_na_auditoria_desfaz_decisao(self):
        obs = self.alerta('evento.1')
        with patch('inventario.aplicacao.reconciliacao_ativo.registrar_evento', side_effect=RuntimeError('falha de teste')):
            with self.assertRaises(RuntimeError):
                registrar(obs.pk, self.a.pk, 'CONFIRMADA', 'Teste', self.usuario)
        self.assertFalse(ReconciliacaoObservacao.objects.exists())

    def test_contexto_por_ultima_decisao_e_permissoes_de_servico(self):
        obs = self.alerta('evento.contexto')
        perimetro = PerimetroRelacoes.objects.create(nome='operacao', descricao='Serviços',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.a)
        servico = ServicoNegocio.objects.create(nome='Portal reservado', descricao='Portal', responsavel='Equipe',
            impacto_interrupcao='Indisponibilidade', criticidade=3, perimetro=perimetro, criado_por=self.usuario)
        registrar(obs.pk, self.a.pk, 'CONFIRMADA', 'Agente conferido', self.usuario)
        url = reverse('observacao_detalhe', args=[obs.pk])
        resposta = self.client.get(url)
        self.assertContains(resposta, reverse('servico_negocio', args=[servico.pk]))
        self.assertContains(resposta, 'não demonstra que o serviço foi afetado')
        registrar(obs.pk, self.a.pk, 'REJEITADA', 'Nova evidência contradiz a anterior', self.usuario)
        resposta = self.client.get(url)
        self.assertContains(resposta, 'Associação rejeitada')
        self.assertNotContains(resposta, reverse('servico_negocio', args=[servico.pk]))
        self.assertEqual(len(resposta.context['decisoes_ativos']), 1)
        usuario = get_user_model().objects.create_user('revisor-sem-servico')
        nomes = ['view_observacaoimportada', 'view_revisaoobservacao', 'add_revisaoobservacao', 'view_ativo']
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(usuario)
        resposta = self.client.get(url)
        self.assertContains(resposta, 'Associação rejeitada')
        self.assertNotContains(resposta, 'Serviços nos perímetros')
        self.assertNotContains(resposta, 'Portal reservado')

    def test_decisao_de_outra_observacao_e_fora_da_retencao_nao_aparece(self):
        obs = self.alerta('evento.alvo')
        outra = self.alerta('evento.outro')
        registrar(outra.pk, self.a.pk, 'CONFIRMADA', 'Outra observação', self.usuario)
        velha = registrar(obs.pk, self.b.pk, 'REJEITADA', 'Decisão expirada', self.usuario)
        ReconciliacaoObservacao.objects.filter(pk=velha.pk).update(criada_em=timezone.now()-timedelta(days=91))
        resposta = self.client.get(reverse('observacao_detalhe', args=[obs.pk]))
        self.assertContains(resposta, 'Nenhuma decisão visível para esta observação')
        self.assertNotContains(resposta, 'Outra observação')
        self.assertNotContains(resposta, 'Decisão expirada')
