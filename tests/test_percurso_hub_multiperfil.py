"""Percurso automatizado com contas fictícias; não representa usuários reais."""
import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from inventario.aplicacao.observacoes import importar
from inventario.aplicacao.politica_fila import publicar
from inventario.aplicacao.reconciliacao_ativo import registrar as reconciliar
from inventario.aplicacao.relacoes import salvar_relacao
from inventario.models import (Incidencia, Investigacao, MembroPerimetro, ObservacaoImportada,
    PerimetroRelacoes, ReconciliacaoObservacao, RegistroInvestigacao, ServicoNegocio)
from .base import BancoTeste


@override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
class PercursoHubMultiperfil(BancoTeste):
    def test_fluxo_entre_gerente_operador_e_auditor(self):
        call_command('configurar_grupos', verbosity=0)
        usuarios = {}
        for papel, grupo in [('gerente', 'Gerentes'), ('operador', 'Operadores'), ('auditor', 'Auditores')]:
            usuario = get_user_model().objects.create_user(f'{papel}-hub')
            usuario.groups.add(Group.objects.get(name=grupo))
            usuarios[papel] = usuario
        gerente, operador, auditor = (usuarios[p] for p in ('gerente', 'operador', 'auditor'))

        perimetro = PerimetroRelacoes.objects.create(nome='servico-laboratorio', descricao='Ambiente sintético',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.b)
        ServicoNegocio.objects.create(nome='Serviço fictício', descricao='Teste', responsavel='Equipe fictícia',
            impacto_interrupcao='Exemplo', criticidade=3, perimetro=perimetro, criado_por=self.usuario)
        hoje = timezone.localdate()
        salvar_relacao({'origem_id': self.a.pk, 'destino_id': self.b.pk, 'tipo': 'REDE', 'escopo': 'rede-lab',
            'protocolo': 'tcp', 'porta': 443, 'principal': '', 'privilegio': '', 'fonte': 'Ensaio',
            'evidencia': 'Relação sintética declarada', 'observada_em': hoje,
            'revisar_em': hoje + timedelta(days=30), 'vigente': True}, self.usuario)

        antes = list(Incidencia.objects.order_by('pk').values('pk', 'status', 'ativo_id', 'vulnerabilidade_id'))
        agora = timezone.now()
        alerta = {'timestamp': agora.isoformat(), 'id': 'evento-lab.1',
                  'rule': {'id': '100001', 'level': 7}, 'agent': {'id': '001'}}
        importar('wazuh', json.dumps(alerta).encode(), 'wazuh-lab', '1', agora.isoformat(), 'MEDIA', gerente)
        observacao = ObservacaoImportada.objects.latest('pk')
        reconciliar(observacao.pk, self.a.pk, 'CONFIRMADA', 'Associação revisada no laboratório', gerente)
        politica = publicar(gerente, .6, 8, 'Capacidade de triagem hipotética', 'ambiente')

        self.autenticar(operador)
        fila = self.client.get(reverse('fila_decisoes'))
        self.assertContains(fila, f'revisão de limiares #{politica.pk}')
        self.assertEqual(self.client.get(reverse('reconciliar_observacao', args=[observacao.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('investigacao_criar', args=[self.i.pk]),
            {'titulo': 'Investigar incidência fictícia'}).status_code, 302)
        investigacao = Investigacao.objects.get()
        url_registro = reverse('investigacao_registrar', args=[investigacao.pk])
        self.assertEqual(self.client.post(url_registro,
            {'tipo': 'HIPOTESE', 'descricao': 'Verificar o componente antes de concluir.'}).status_code, 302)
        grafo = self.client.get(reverse('grafo_relacoes'), {'tipo': 'REDE', 'escopo': 'rede-lab',
            'origem': self.a.pk, 'limite': 50})
        self.assertContains(grafo, 'Serviço fictício')

        self.autenticar(auditor)
        self.assertContains(self.client.get(reverse('investigacao_detalhe', args=[investigacao.pk])),
            'Verificar o componente antes de concluir.')
        self.assertEqual(self.client.post(url_registro, {'tipo': 'CONCLUSAO', 'descricao': 'Sem acesso'}).status_code, 403)
        self.assertEqual(RegistroInvestigacao.objects.get().autor_id, operador.pk)
        self.assertEqual(ReconciliacaoObservacao.objects.get().autor_id, gerente.pk)
        self.assertEqual(list(Incidencia.objects.order_by('pk').values('pk', 'status', 'ativo_id', 'vulnerabilidade_id')), antes)
