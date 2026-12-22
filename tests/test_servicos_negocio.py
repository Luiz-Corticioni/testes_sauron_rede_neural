from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.urls import reverse

from inventario.models import MembroPerimetro, PerimetroRelacoes, RegistroAuditoria, ServicoNegocio
from .base import BancoTesteComBackup


class ServicosNegocio(BancoTesteComBackup):
    def setUp(self):
        super().setUp()
        self.perimetro = PerimetroRelacoes.objects.create(nome='pedidos', descricao='Loja de exemplo',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=self.perimetro, ativo=self.a)
        self.dados = {'nome': 'Vendas', 'descricao': 'Serviço de pedidos', 'responsavel': 'Equipe',
                      'impacto_interrupcao': 'Pedidos indisponíveis', 'criticidade': '4',
                      'objetivo_recuperacao_horas': '2', 'perimetro': self.perimetro.pk}

    def test_cadastro_e_ficha_reutilizam_perimetro_e_auditoria(self):
        resposta = self.client.post(reverse('servico_negocio_novo'), self.dados, follow=True)
        self.assertEqual(resposta.status_code, 200)
        servico = ServicoNegocio.objects.get(nome='Vendas')
        self.assertEqual(servico.criado_por, self.usuario)
        self.assertContains(resposta, self.a.hostname)
        self.assertContains(resposta, 'CVE-2021-44228')
        self.assertContains(resposta, 'não comprova conectividade')
        self.assertContains(resposta, 'Analisar alcance e evidências')

    def test_ficha_abre_incidencia_exata_no_contexto_do_servico(self):
        self.client.post(reverse('servico_negocio_novo'), self.dados)
        servico = ServicoNegocio.objects.get(nome='Vendas')
        resposta = self.client.get(reverse('servico_negocio', args=[servico.pk]))
        self.assertContains(resposta, f'?incidencia={self.i.pk}&amp;servico={servico.pk}', html=False)
        fila = self.client.get(reverse('fila_decisoes'), {'incidencia': self.i.pk, 'servico': servico.pk})
        self.assertEqual([item['incidencia'].pk for item in fila.context['itens']], [self.i.pk])
        MembroPerimetro.objects.filter(perimetro=self.perimetro, ativo=self.a).delete()
        fila = self.client.get(reverse('fila_decisoes'), {'incidencia': self.i.pk, 'servico': servico.pk})
        self.assertEqual(fila.context['pagina'].paginator.count, 0)

    def test_ficha_sinaliza_quando_ativos_e_incidencias_sao_truncados(self):
        from inventario.models import Ativo, Incidencia, Vulnerabilidade
        self.client.post(reverse('servico_negocio_novo'), self.dados)
        servico = ServicoNegocio.objects.get(nome='Vendas')
        ativos = [Ativo(id=f'Z{n:06}', id_numerico=10000+n, tipo='1', nome=f'Ativo {n}',
                        hostname=f'ativo-contexto-{n}', fabricante='Exemplo', sala=self.sala) for n in range(100)]
        Ativo.objects.bulk_create(ativos)
        MembroPerimetro.objects.bulk_create([MembroPerimetro(perimetro=self.perimetro, ativo=a) for a in ativos])
        vulnerabilidades = [Vulnerabilidade(id=f'VUL-CTX-{n:04}', descricao='Teste', categoria='RCE', cvss=5)
                            for n in range(50)]
        Vulnerabilidade.objects.bulk_create(vulnerabilidades)
        Incidencia.objects.bulk_create([Incidencia(id=f'INC-CTX-{n:04}', ativo=self.a, vulnerabilidade=v)
                                       for n, v in enumerate(vulnerabilidades)])
        resposta = self.client.get(reverse('servico_negocio', args=[servico.pk]))
        self.assertEqual(len(resposta.context['membros']), 100)
        self.assertEqual(len(resposta.context['incidencias']), 50)
        self.assertContains(resposta, 'outros ativos no perímetro além dos 100 exibidos')
        self.assertContains(resposta, 'outras incidências no perímetro além das 50 exibidas')
        grafo = self.client.get(reverse('grafo_relacoes'), {'tipo': 'NEGOCIO', 'escopo': self.perimetro.nome,
                                                           'origem': self.a.pk, 'limite': 50})
        self.assertContains(grafo, 'Grafo limitado aos membros operacionais')
        self.assertTrue(RegistroAuditoria.objects.filter(acao='CRIAR', entidade='ServicoNegocio',
            entidade_id=str(servico.pk), usuario=self.usuario).exists())

    def test_leitor_do_servico_sem_permissao_nao_ve_cves(self):
        from inventario.aplicacao.cobertura import LEITURA
        self.client.post(reverse('servico_negocio_novo'), self.dados)
        servico = ServicoNegocio.objects.get(nome='Vendas')
        usuario = get_user_model().objects.create_user('leitor-sem-cve', password='senha-teste-123')
        nomes = [p.split('.')[1] for p in LEITURA] + ['view_serviconegocio']
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(usuario)
        resposta = self.client.get(reverse('servico_negocio', args=[servico.pk]))
        self.assertContains(resposta, self.a.hostname)
        self.assertContains(resposta, 'Incidências e vulnerabilidades exigem permissões específicas.')
        self.assertNotContains(resposta, 'CVE-2021-44228')

    def test_leitor_nao_pode_cadastrar_nem_acessar_sem_cobertura(self):
        from inventario.aplicacao.cobertura import LEITURA
        usuario = get_user_model().objects.create_user('leitor-servico', password='senha-teste-123')
        nomes = [permissao.split('.')[1] for permissao in LEITURA] + ['view_serviconegocio']
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(usuario)
        self.assertEqual(self.client.get(reverse('servicos_negocio')).status_code, 200)
        self.assertEqual(self.client.post(reverse('servico_negocio_novo'), self.dados).status_code, 403)
        usuario.user_permissions.remove(Permission.objects.get(content_type__app_label='inventario', codename='view_revisaocobertura'))
        usuario = get_user_model().objects.get(pk=usuario.pk)
        self.autenticar(usuario)
        self.assertEqual(self.client.get(reverse('servicos_negocio')).status_code, 403)
        self.assertFalse(ServicoNegocio.objects.exists())

    def test_dados_invalidos_nao_sao_salvos(self):
        self.dados['criticidade'] = '5'
        resposta = self.client.post(reverse('servico_negocio_novo'), self.dados)
        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(ServicoNegocio.objects.exists())

    def test_edicao_concorrente_nao_sobrescreve_alteracao(self):
        self.client.post(reverse('servico_negocio_novo'), self.dados)
        servico = ServicoNegocio.objects.get(nome='Vendas')
        versao = servico.atualizado_em.isoformat()
        url = reverse('servico_negocio_editar', args=[servico.pk])
        primeira = self.dados | {'responsavel': 'Equipe nova', 'versao': versao}
        self.assertEqual(self.client.post(url, primeira).status_code, 302)
        resposta = self.client.post(url, self.dados | {'responsavel': 'Dado antigo', 'versao': versao})
        self.assertContains(resposta, 'O serviço mudou')
        servico.refresh_from_db()
        self.assertEqual(servico.responsavel, 'Equipe nova')

    def test_sem_permissao_de_alterar_nao_edita(self):
        from inventario.aplicacao.cobertura import LEITURA
        self.client.post(reverse('servico_negocio_novo'), self.dados)
        servico = ServicoNegocio.objects.get(nome='Vendas')
        usuario = get_user_model().objects.create_user('leitor-sem-edicao', password='senha-teste-123')
        nomes = [p.split('.')[1] for p in LEITURA] + ['view_serviconegocio']
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(usuario)
        self.assertEqual(self.client.get(reverse('servico_negocio_editar', args=[servico.pk])).status_code, 403)

    def test_backup_inclui_servico_e_perimetro(self):
        import json
        from cryptography.fernet import Fernet
        from django.test import override_settings
        from inventario.infraestrutura.backup import backup_sqlite
        self.client.post(reverse('servico_negocio_novo'), self.dados)
        chave = Fernet.generate_key()
        with override_settings(SAURON_BACKUP_KEY=chave.decode(), SAURON_BACKUP_DESTINO_ADICIONAL=''):
            registros = json.loads(Fernet(chave).decrypt(backup_sqlite().read_bytes()))
        servico = next(item for item in registros if item['model'] == 'inventario.serviconegocio')
        self.assertEqual(servico['fields']['perimetro'], self.perimetro.pk)
        self.assertTrue(any(item['model'] == 'inventario.membroperimetro' for item in registros))

    def test_servico_mostra_relatorios_dos_ativos_do_perimetro(self):
        from django.utils import timezone
        from inventario.models import RelatorioScanner
        self.client.post(reverse('servico_negocio_novo'), self.dados)
        servico = ServicoNegocio.objects.get(nome='Vendas')
        relatorio = RelatorioScanner.objects.create(ativo=self.a, escopo='Aplicação de pedidos',
            origem='Trivy de laboratório', observado_em=timezone.now(), sha256='a'*64,
            achados=[], ignorados=2, importado_por=self.usuario)
        outro = RelatorioScanner.objects.create(ativo=self.b, escopo='Ambiente externo',
            origem='Origem externa', observado_em=timezone.now(), sha256='b'*64,
            achados=[], importado_por=self.usuario)
        resposta = self.client.get(reverse('servico_negocio', args=[servico.pk]))
        self.assertEqual(resposta['Cache-Control'], 'no-store')
        self.assertContains(resposta, reverse('scanner_detalhe', args=[relatorio.pk]))
        self.assertContains(resposta, 'Trivy de laboratório')
        self.assertContains(resposta, 'ignorados: 2')
        self.assertNotContains(resposta, reverse('scanner_detalhe', args=[outro.pk]))
        self.assertNotContains(resposta, 'Origem externa')
        self.assertContains(resposta, 'não confirma que o serviço foi verificado')

    def test_servico_oculta_relatorios_sem_permissoes_de_documentos(self):
        from django.utils import timezone
        from inventario.aplicacao.cobertura import LEITURA
        from inventario.models import RelatorioScanner
        self.client.post(reverse('servico_negocio_novo'), self.dados)
        servico = ServicoNegocio.objects.get(nome='Vendas')
        RelatorioScanner.objects.create(ativo=self.a, escopo='Escopo reservado', origem='Fonte reservada',
            observado_em=timezone.now(), sha256='a'*64, achados=[], importado_por=self.usuario)
        usuario = get_user_model().objects.create_user('leitor-sem-scanner', password='senha-teste-123')
        nomes = [p.split('.')[1] for p in LEITURA] + ['view_serviconegocio']
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(usuario)
        resposta = self.client.get(reverse('servico_negocio', args=[servico.pk]))
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, 'Fonte reservada')
        self.assertNotContains(resposta, 'Escopo reservado')
        self.assertNotContains(resposta, 'Relatórios de scanner dos ativos declarados')

    def test_servico_limita_relatorios_e_identifica_lista_incompleta(self):
        from datetime import timedelta
        from django.utils import timezone
        from inventario.models import RelatorioScanner
        self.client.post(reverse('servico_negocio_novo'), self.dados)
        servico = ServicoNegocio.objects.get(nome='Vendas')
        for numero in range(21):
            RelatorioScanner.objects.create(ativo=self.a, escopo='teste', origem='scanner',
                observado_em=timezone.now()-timedelta(days=numero), sha256=f'{numero:064x}',
                achados=[], importado_por=self.usuario)
        resposta = self.client.get(reverse('servico_negocio', args=[servico.pk]))
        self.assertEqual(len(resposta.context['relatorios_scanner']), 20)
        self.assertContains(resposta, 'Existem outros relatórios além dos 20 exibidos')
        self.assertGreater(resposta.context['relatorios_scanner'][0].observado_em,
                           resposta.context['relatorios_scanner'][-1].observado_em)
