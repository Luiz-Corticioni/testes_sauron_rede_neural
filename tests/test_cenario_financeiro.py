from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from inventario.aplicacao.cenario_financeiro import calcular_cenario, criar_cenario
from inventario.infraestrutura.limite_simulacoes import LimiteSimulacoes
from inventario.models import CenarioFinanceiro, RegistroAuditoria
from .base import BancoTeste


class CenáriosFinanceiros(BancoTeste):
    def test_nucleo_afetacao_recusa_custos_e_chances_invalidos(self):
        from inventario.matematica.cenario_financeiro import simular_afetacao_condicional
        c = self.salvar(probabilidade=Decimal('1'), custo_hora=Decimal('0'), custo_adicional=Decimal('100'))
        valido = {'probabilidade_condicional': Decimal('1'), 'custo_hora': Decimal('0'), 'custo_adicional': Decimal('20')}
        resultado = simular_afetacao_condicional(c, [valido], n=100, seed=7)
        self.assertEqual(resultado['atual']['media'], 120)
        self.assertEqual(resultado, simular_afetacao_condicional(c, [valido], n=100, seed=7))
        invalidos = [None, [], [None], [{}], [valido] * 11,
                     [valido | {'probabilidade_condicional': -0.1}],
                     [valido | {'probabilidade_condicional': float('nan')}],
                     [valido | {'probabilidade_condicional': True}],
                     [valido | {'custo_hora': '10'}],
                     [valido | {'custo_hora': 10**1000}],
                     [valido | {'custo_adicional': Decimal('Infinity')}],
                     [valido | {'custo_adicional': Decimal('1000000000000')}]]
        for impactos in invalidos:
            with self.subTest(impactos=str(impactos)[:80]), self.assertRaises(ValueError):
                simular_afetacao_condicional(c, impactos, n=100, seed=7)
        c.custo_adicional = Decimal('999999999999.90')
        no_limite = valido | {'custo_adicional': Decimal('0.10')}
        self.assertEqual(simular_afetacao_condicional(c, [no_limite], n=100)['atual']['media'], 1e12)

    def test_perda_secundaria_condicional_e_curva_de_excedencia(self):
        c = self.salvar(probabilidade=Decimal('1'), probabilidade_apos=Decimal('0'),
                        controle='Hipótese de controle', custo_hora=Decimal('0'), custo_adicional=Decimal('100'))
        secundaria = {'probabilidade': 1., 'minimo': 10., 'moda': 20., 'maximo': 30.}
        r = calcular_cenario(c, self.usuario, n=1000, seed=7, limite=100, secundaria=secundaria)
        self.assertIsNone(r['qualidade_dados']['score'])
        self.assertIsNone(r['qualidade_dados']['componentes'][-1]['percentual'])
        self.assertEqual(r, calcular_cenario(c, self.usuario, n=1000, seed=7, limite=100, secundaria=secundaria))
        self.assertEqual(r['componentes']['media_primaria'], 100)
        self.assertEqual(r['componentes']['eventos_secundarios'], 1000)
        self.assertAlmostEqual(r['atual']['media'], r['componentes']['media_primaria'] + r['componentes']['media_secundaria'])
        self.assertEqual(r['apos']['media'], 0)
        self.assertEqual(r['excedencia'], 1)
        pontos = r['excedencia_pontos']
        self.assertEqual(pontos[0]['valor'], 0)
        self.assertEqual(pontos[-1]['percentual'], 0)
        self.assertTrue(all(a['percentual'] >= b['percentual'] for a, b in zip(pontos, pontos[1:])))
        zero = calcular_cenario(c, self.usuario, n=100, secundaria=secundaria | {'probabilidade': 0.})
        self.assertEqual(zero['componentes']['eventos_secundarios'], 0)
        self.assertEqual(zero['atual']['media'], 100)
        with self.assertRaises(ValueError):
            calcular_cenario(c, self.usuario, n=100, secundaria=secundaria | {'minimo': 40.})
        c.probabilidade = Decimal('0')
        self.assertEqual(calcular_cenario(c, self.usuario, n=100, secundaria=secundaria)['componentes']['eventos_secundarios'], 0)

    def test_formulario_exige_origem_e_custos_distintos_na_perda_secundaria(self):
        c = self.salvar(probabilidade=Decimal('1'), custo_hora=Decimal('0'), custo_adicional=Decimal('100'))
        url = f'/cenarios-financeiros/{c.pk}/'
        entrada = {'n': 100, 'seed': 42, 'chance_secundaria': '1', 'secundaria_min': '10',
                   'secundaria_moda': '20', 'secundaria_max': '30', 'secundaria_origem': 'Exemplo fictício',
                   'secundaria_sem_sobreposicao': 'on'}
        resposta = self.client.post(url, entrada)
        self.assertContains(resposta, 'Qualidade das evidências')
        self.assertContains(resposta, 'Composição da média simulada')
        self.assertContains(resposta, 'Quanto pode ultrapassar cada valor?')
        self.assertGreater(resposta.context['resultado']['componentes']['media_secundaria'], 0)
        entrada.pop('secundaria_sem_sobreposicao')
        self.assertContains(self.client.post(url, entrada), 'confirme que não há sobreposição')
        self.assertEqual(CenarioFinanceiro.objects.count(), 1)

    def dados(self, **alteracoes):
        dados = {"nome": "Faturamento fictício", "ativo": self.a, "descricao": "Paralisação demonstrativa",
                 "probabilidade": Decimal("0.5"), "probabilidade_apos": None, "controle": "",
                 "horas_min": Decimal("4"), "horas_moda": Decimal("8"), "horas_max": Decimal("24"),
                 "custo_hora": Decimal("1000"), "custo_adicional": Decimal("2000"),
                 "funcionarios_afetados": None, "contas_privilegiadas": None,
                 "origem": "Empresa fictícia; hipótese didática", "qualidade": "SIMULADO",
                 "data_referencia": timezone.localdate()}
        return dados | alteracoes

    def salvar(self, **alteracoes):
        return criar_cenario(CenarioFinanceiro(**self.dados(**alteracoes)), self.usuario)

    def test_comparacao_reprodutivel_sem_calcular_probabilidade_com_epss(self):
        c = self.salvar(probabilidade=Decimal("1"), probabilidade_apos=Decimal("0"), controle="Hipótese: controle adicional")
        a = calcular_cenario(c, self.usuario, n=1000, seed=9, limite=0)
        self.assertEqual(a, calcular_cenario(c, self.usuario, n=1000, seed=9, limite=0))
        self.assertEqual(a["eventos"], 1000)
        self.assertEqual(a["excedencia"], 1)
        self.assertEqual(a["apos"]["media"], 0)
        self.assertEqual(a["diferenca_media"], a["atual"]["media"])
        self.assertEqual(a["horizonte_dias"], 30)
        c.funcionarios_afetados = 999
        c.contas_privilegiadas = 50
        self.assertEqual(a, calcular_cenario(c, self.usuario, n=1000, seed=9, limite=0))

    def test_casos_extremos_e_custo_adicional(self):
        c = self.salvar(probabilidade=Decimal("0"))
        r = calcular_cenario(c, self.usuario, n=100)
        self.assertEqual(r["atual"]["media"], 0)
        self.assertIsNone(r["perda_media_condicional"])
        c.probabilidade = Decimal("1")
        c.custo_hora = 0
        c.custo_adicional = 250
        r = calcular_cenario(c, self.usuario, n=100)
        self.assertEqual(r["atual"]["media"], 250)
        self.assertEqual(r["atual"]["P95"], 250)

    def test_janela_corta_horas_apos_30_dias(self):
        c = self.salvar(probabilidade=Decimal("1"), horas_min=Decimal("700"), horas_moda=Decimal("710"),
                        horas_max=Decimal("720"), custo_hora=Decimal("1"), custo_adicional=Decimal("0"))
        r = calcular_cenario(c, self.usuario, n=10000, seed=7)
        self.assertGreater(r["atual"]["media"], 340)
        self.assertLess(r["atual"]["media"], 370)

    def test_dados_invalidos_nao_sao_gravados(self):
        exemplos = [{"horas_min": Decimal("9")}, {"probabilidade": Decimal("1.1")},
                    {"data_referencia": timezone.localdate() + timedelta(days=1)},
                    {"probabilidade_apos": Decimal("0.3")}, {"controle": "Controle sem hipótese"},
                    {"qualidade": "INVALIDA"}, {"custo_hora": Decimal("-1")}]
        for dados in exemplos:
            with self.subTest(dados=dados), self.assertRaises(ValidationError):
                self.salvar(**dados)
        self.assertFalse(CenarioFinanceiro.objects.exists())

    def test_autorizacao_e_auditoria_sem_valores_financeiros(self):
        sem = get_user_model().objects.create_user("sem-financas")
        with self.assertRaises(PermissionDenied):
            criar_cenario(CenarioFinanceiro(**self.dados()), sem)
        c = self.salvar()
        with self.assertRaises(PermissionDenied):
            calcular_cenario(c, sem, n=100)
        registro = RegistroAuditoria.objects.filter(acao="CRIAR", entidade="CenarioFinanceiro").latest("id")
        self.assertEqual(registro.usuario_id, self.usuario.pk)
        self.assertNotIn("1000", str(registro.detalhes))
        with patch("inventario.aplicacao.cenario_financeiro.registrar_evento", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.salvar(nome="Falha")
        self.assertEqual(CenarioFinanceiro.objects.count(), 1)

    def test_formulario_resultado_permissao_mfa_e_csrf(self):
        entrada = self.dados()
        entrada["ativo"] = self.a.pk
        entrada["data_referencia"] = entrada["data_referencia"].isoformat()
        entrada["funcionarios_afetados"] = ""
        entrada["contas_privilegiadas"] = ""
        entrada["probabilidade_apos"] = ""
        r = self.client.post("/cenarios-financeiros/novo/", entrada)
        self.assertEqual(r.status_code, 302)
        c = CenarioFinanceiro.objects.get()
        url = f"/cenarios-financeiros/{c.pk}/"
        r = self.client.post(url, {"n": 100, "seed": 42, "limite": 5000})
        self.assertContains(r, "Resultado simulado")
        self.assertContains(r, "não um valor garantido")
        self.assertEqual(r.context["resultado"]["versao_modelo"], "sauron.interrupcao/30d-v2")
        with patch("inventario.aplicacao.cenario_financeiro.vaga_simulacao", side_effect=LimiteSimulacoes("ocupado")):
            self.assertEqual(self.client.post(url, {"n": 100, "seed": 42}).status_code, 429)
        sem = get_user_model().objects.create_user("sem-cenario")
        self.autenticar(sem)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {"n": 100, "seed": 42}).status_code, 403)
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(url).url, "/mfa/")
        cliente = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, cliente)
        self.assertEqual(cliente.post(url, {"n": 100, "seed": 42}).status_code, 403)

    def test_proveniencia_por_grupo_exige_conjunto_completo_e_e_exportada(self):
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade, exportacao_sensibilidade
        entrada = self.dados() | {'ativo': self.a.pk, 'data_referencia': timezone.localdate().isoformat(),
            'funcionarios_afetados': '', 'contas_privilegiadas': '', 'probabilidade_apos': '',
            'probabilidade_origem': 'Estimativa da equipe', 'probabilidade_qualidade': 'ESTIMADO',
            'probabilidade_confianca': 'MEDIA', 'probabilidade_responsavel': 'Equipe de risco',
            'probabilidade_data': timezone.localdate().isoformat()}
        incompleta = entrada | {'probabilidade_responsavel': ''}
        self.assertContains(self.client.post('/cenarios-financeiros/novo/', incompleta), 'preencha origem, tipo, confiança')
        futura = entrada | {'probabilidade_data': (timezone.localdate() + timedelta(days=1)).isoformat()}
        self.assertContains(self.client.post('/cenarios-financeiros/novo/', futura), 'A data não pode estar no futuro')
        self.assertFalse(CenarioFinanceiro.objects.exists())
        resposta = self.client.post('/cenarios-financeiros/novo/', entrada)
        self.assertEqual(resposta.status_code, 302)
        cenario = CenarioFinanceiro.objects.get()
        self.assertEqual(cenario.proveniencia_premissas['probabilidade']['confianca'], 'MEDIA')
        self.assertContains(self.client.get(resposta.url), 'Equipe de risco')
        self.assertContains(self.client.get(resposta.url), 'proveniência por grupo não informada')
        pagina = self.client.post(resposta.url, {'n': 100, 'seed': 42})
        self.assertContains(pagina, 'Grupos com proveniência declarada')
        self.assertContains(pagina, 'Sem declaração: Duração, Custos')
        simulacao = calcular_cenario(cenario, self.usuario, n=100, seed=42)
        componente = next(item for item in simulacao['qualidade_dados']['componentes']
                          if item['codigo'] == 'proveniencia_grupos')
        self.assertEqual((componente['validos'], componente['total']), (1, 3))
        self.assertIn('Duração, Custos', componente['motivo'])
        self.assertIn('não comprova qualidade', componente['motivo'])
        resultado = analisar_sensibilidade(cenario, self.usuario, {'probabilidade': (0, 1)}, n=100, seed=42)
        exportado = exportacao_sensibilidade(cenario, resultado, 'Faixa sintética')
        self.assertEqual(exportado['premissas']['proveniencia_premissas'], cenario.proveniencia_premissas)
        cenario.proveniencia_premissas = {}
        sem_proveniencia = calcular_cenario(cenario, self.usuario, n=100, seed=42)
        self.assertEqual({k: v for k, v in simulacao.items() if k != 'qualidade_dados'},
                         {k: v for k, v in sem_proveniencia.items() if k != 'qualidade_dados'})
        componente = next(item for item in sem_proveniencia['qualidade_dados']['componentes']
                          if item['codigo'] == 'proveniencia_grupos')
        self.assertEqual((componente['validos'], componente['total']), (0, 3))
        cenario.proveniencia_premissas = {'custos': {'qualidade': []}}
        with self.assertRaises(ValidationError):
            cenario.full_clean()

    def test_proveniencia_armazenada_invalida_nao_fabrica_qualidade_nem_quebra_tela(self):
        from inventario.aplicacao.qualidade_dados import qualidade_premissas
        cenario = self.salvar()
        url = reverse('cenario_financeiro_detalhe', args=[cenario.pk])
        for dados in ({'custos': {'qualidade': []}}, [], {'custos': {'origem': 'texto privado'}}, {'desconhecido': {}}):
            with self.subTest(dados=dados):
                CenarioFinanceiro.objects.filter(pk=cenario.pk).update(proveniencia_premissas=dados)
                cenario.refresh_from_db()
                qualidade = qualidade_premissas(cenario)
                componente = next(i for i in qualidade['componentes'] if i['codigo'] == 'proveniencia_grupos')
                self.assertEqual(componente['validos'], 0)
                resposta = self.client.get(url)
                self.assertContains(resposta, 'proveniência inválida ou indisponível')
                self.assertNotContains(resposta, 'texto privado')
                resposta = self.client.post(url, {'n': 100, 'seed': 42})
                self.assertEqual(resposta.status_code, 200)
                self.assertContains(resposta, 'Não foi possível validar as premissas do cenário')

    def test_cenario_invalido_nao_gera_erro_500_nas_outras_analises(self):
        from inventario.models import ExecucaoSensibilidade
        cenario = self.salvar()
        CenarioFinanceiro.objects.filter(pk=cenario.pk).update(proveniencia_premissas={'custos': {'origem': 'privado'}})
        compartilhado = {'escopo': 'Empresa', 'sem_sobreposicao': 'on', 'n': 100, 'seed': 42,
            'servicos-TOTAL_FORMS': '1', 'servicos-INITIAL_FORMS': '0', 'servicos-MIN_NUM_FORMS': '0',
            'servicos-MAX_NUM_FORMS': '10', 'servicos-0-ativo': self.b.pk, 'servicos-0-custo_hora': '0',
            'servicos-0-custo_adicional': '20', 'servicos-0-justificativa': 'Custo sintético'}
        resposta = self.client.post(f'/cenarios-financeiros/{cenario.pk}/compartilhado/', compartilhado)
        self.assertContains(resposta, 'Não foi possível validar as premissas do cenário')
        dados = {'origem': 'Faixas sintéticas', 'probabilidade_min': '0.1', 'probabilidade_max': '0.8',
                 'n': 100, 'seed': 42}
        for acao in ('analisar', 'exportar', 'guardar', 'global', 'global_exportar', 'global_guardar'):
            with self.subTest(acao=acao):
                resposta = self.client.post(f'/cenarios-financeiros/{cenario.pk}/sensibilidade/', dados | {'acao': acao})
                self.assertContains(resposta, 'Não foi possível validar as premissas do cenário')
                self.assertNotIn('attachment', resposta.get('Content-Disposition', ''))
                self.assertNotContains(resposta, 'privado')
        self.assertFalse(ExecucaoSensibilidade.objects.exists())
        cenario.refresh_from_db()
        self.assertEqual(cenario.proveniencia_premissas, {'custos': {'origem': 'privado'}})

    def test_sensibilidade_usa_mesmas_amostras_e_casos_extremos(self):
        c = self.salvar(probabilidade=Decimal("1"))
        resultado = calcular_cenario(c, self.usuario, n=1000, seed=11)
        faixa = resultado["sensibilidade_duracao"]
        self.assertLessEqual(faixa["media_min"], faixa["media_base"])
        self.assertLessEqual(faixa["media_base"], faixa["media_max"])
        self.assertEqual(faixa["media_base"], resultado["atual"]["media"])
        c.probabilidade = Decimal("0")
        faixa = calcular_cenario(c, self.usuario, n=100, seed=11)["sensibilidade_duracao"]
        self.assertEqual((faixa["media_min"], faixa["media_base"], faixa["media_max"]), (0, 0, 0))

    def test_dependencias_de_negocio_respeitam_direcao_escopo_e_permissoes(self):
        from django.contrib.auth.models import Permission
        from inventario.aplicacao.relacoes import salvar_relacao
        c = self.salvar()
        hoje = timezone.localdate()
        dados = {"origem_id": self.a.pk, "destino_id": self.b.pk, "tipo": "NEGOCIO", "escopo": "Faturamento",
                 "protocolo": "", "porta": 0, "principal": "", "privilegio": "", "fonte": "Exemplo",
                 "evidencia": "Declaração sintética", "observada_em": hoje, "revisar_em": hoje + timedelta(days=30), "vigente": True}
        salvar_relacao(dados, self.usuario)
        salvar_relacao({**dados, "escopo": "Outro escopo", "origem_id": self.b.pk, "destino_id": self.a.pk}, self.usuario)
        url = f"/cenarios-financeiros/{c.pk}/dependencias/"
        r = self.client.get(url, {"escopo": "Faturamento"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["resultado"]["alcance_base"], 1)
        self.assertEqual(r.context["resultado"]["itens"][0]["id"], self.b.pk)
        self.assertContains(r, "não modifica a simulação financeira")
        r = self.client.get(url, {"escopo": "Não cadastrado"})
        self.assertEqual(r.context["resultado"]["alcance_base"], 0)
        self.assertContains(r, "Relação ausente não comprova isolamento")
        sem_relacoes = get_user_model().objects.create_user("somente-financeiro")
        sem_relacoes.user_permissions.add(*Permission.objects.filter(content_type__app_label="inventario", codename__in=["view_ativo", "view_cenariofinanceiro"]))
        self.autenticar(sem_relacoes)
        self.assertEqual(self.client.get(url, {"escopo": "Faturamento"}).status_code, 403)
        self.assertNotContains(self.client.get(f"/cenarios-financeiros/{c.pk}/"), "Analisar dependências")

    def test_dependencias_nao_duplicam_ciclo_e_excluem_relacao_vencida(self):
        from inventario.aplicacao.relacoes import salvar_relacao
        from inventario.models import Ativo
        c = self.salvar()
        terceiro = Ativo.objects.create(tipo="1", nome="Sistema dependente", fabricante="Exemplo", sala=self.sala)
        quarto = Ativo.objects.create(tipo="1", nome="Sistema vencido", fabricante="Exemplo", sala=self.sala)
        hoje = timezone.localdate()
        base = {"tipo": "NEGOCIO", "escopo": "Empresa", "protocolo": "", "porta": 0, "principal": "", "privilegio": "",
                "fonte": "Exemplo", "evidencia": "Dado sintético", "observada_em": hoje - timedelta(days=1),
                "revisar_em": hoje + timedelta(days=30), "vigente": True}
        for origem, destino in ((self.a, self.b), (self.b, terceiro), (self.a, terceiro), (terceiro, self.a)):
            salvar_relacao({**base, "origem_id": origem.pk, "destino_id": destino.pk}, self.usuario)
        salvar_relacao({**base, "origem_id": self.a.pk, "destino_id": quarto.pk, "revisar_em": hoje}, self.usuario)
        r = self.client.get(f"/cenarios-financeiros/{c.pk}/dependencias/", {"escopo": "Empresa"})
        self.assertEqual(r.status_code, 200)
        resultado = r.context["resultado"]
        self.assertEqual(resultado["alcance_base"], 2)
        self.assertEqual(resultado["excluidas"], 1)
        self.assertEqual({item["id"] for item in resultado["itens"]}, {self.b.pk, terceiro.pk})
        self.assertEqual(resultado["ciclos_base"]["total_grupos"], 1)

    def test_causa_compartilhada_conta_servicos_uma_vez_em_ciclos_e_caminhos_paralelos(self):
        from inventario.aplicacao.cenario_financeiro import calcular_compartilhado
        from inventario.aplicacao.relacoes import salvar_relacao
        from inventario.models import Ativo, RelacaoAtivos
        terceiro = Ativo.objects.create(tipo="1", nome="Banco de teste", fabricante="Exemplo", sala=self.sala)
        c = self.salvar(probabilidade=Decimal("1"), custo_hora=Decimal("0"), custo_adicional=Decimal("10"))
        hoje = timezone.localdate()
        base = {"tipo": "NEGOCIO", "escopo": "Empresa", "protocolo": "", "porta": 0, "principal": "", "privilegio": "",
                "fonte": "Exemplo", "evidencia": "Dado sintético", "observada_em": hoje - timedelta(days=1),
                "revisar_em": hoje + timedelta(days=30), "vigente": True}
        for origem, destino in ((self.a, self.b), (self.a, terceiro), (self.b, terceiro), (terceiro, self.a)):
            salvar_relacao({**base, "origem_id": origem.pk, "destino_id": destino.pk}, self.usuario)
        impactos = [{"ativo_id": self.b.pk, "custo_hora": Decimal("0"), "custo_adicional": Decimal("20"), "justificativa": "Despesa distinta B"},
                    {"ativo_id": terceiro.pk, "custo_hora": Decimal("0"), "custo_adicional": Decimal("30"), "justificativa": "Despesa distinta C"}]
        resultado = calcular_compartilhado(c, self.usuario, "Empresa", impactos, True, n=100, seed=1)
        self.assertEqual(resultado["atual"]["media"], 60)
        self.assertEqual(resultado["versao_modelo"], "sauron.interrupcao-compartilhada/30d-v1")
        self.assertEqual(len(resultado["custos_servicos"]), 2)
        self.assertEqual(resultado, calcular_compartilhado(c, self.usuario, "Empresa", impactos, True, n=100, seed=1))
        parciais = [{**impactos[0], "probabilidade_condicional": 0}, {**impactos[1], "probabilidade_condicional": 1}]
        parcial = calcular_compartilhado(c, self.usuario, "Empresa", parciais, True, n=100, seed=1)
        self.assertEqual(parcial["atual"]["media"], 40)
        self.assertEqual(parcial["excedencia_pontos"], [{"valor": 0., "percentual": 100.}, {"valor": 40., "percentual": 0.}])
        self.assertEqual(parcial["afetacoes_por_servico"], [0, 100])
        self.assertEqual(parcial, calcular_compartilhado(c, self.usuario, "Empresa", parciais, True, n=100, seed=1))
        meio = [{**impactos[0], "probabilidade_condicional": .5}]
        resultado_meio = calcular_compartilhado(c, self.usuario, "Empresa", meio, True, n=10000, seed=1)
        self.assertGreater(resultado_meio["atual"]["media"], 19)
        self.assertLess(resultado_meio["atual"]["media"], 21)
        with self.assertRaises(ValueError):
            calcular_compartilhado(c, self.usuario, "Empresa", [{**impactos[0], "probabilidade_condicional": 1.1}], True, n=100)
        for lista, declaracao in ((impactos + [impactos[0]], True), (impactos, False),
                                  ([{**impactos[0], "ativo_id": self.a.pk}], True)):
            with self.subTest(lista=lista, declaracao=declaracao), self.assertRaises(ValueError):
                calcular_compartilhado(c, self.usuario, "Empresa", lista, declaracao, n=100)
        RelacaoAtivos.objects.filter(origem=self.a, destino=terceiro, escopo="Empresa").update(vigente=False)
        RelacaoAtivos.objects.filter(origem=self.b, destino=terceiro, escopo="Empresa").update(vigente=False)
        with self.assertRaises(ValueError):
            calcular_compartilhado(c, self.usuario, "Empresa", impactos, True, n=100)

    def test_causa_compartilhada_web_e_permissoes(self):
        from django.contrib.auth.models import Permission
        from inventario.aplicacao.relacoes import salvar_relacao
        c = self.salvar(probabilidade=Decimal("1"), custo_hora=Decimal("0"), custo_adicional=Decimal("10"))
        hoje = timezone.localdate()
        salvar_relacao({"origem_id": self.a.pk, "destino_id": self.b.pk, "tipo": "NEGOCIO", "escopo": "Empresa",
            "protocolo": "", "porta": 0, "principal": "", "privilegio": "", "fonte": "Exemplo", "evidencia": "Sintético",
            "observada_em": hoje, "revisar_em": hoje + timedelta(days=30), "vigente": True}, self.usuario)
        url = f"/cenarios-financeiros/{c.pk}/compartilhado/"
        dados = {"escopo": "Empresa", "sem_sobreposicao": "on", "n": 100, "seed": 42, "limite": "",
                 "servicos-TOTAL_FORMS": "3", "servicos-INITIAL_FORMS": "0", "servicos-MIN_NUM_FORMS": "0", "servicos-MAX_NUM_FORMS": "10",
                 "servicos-0-ativo": self.b.pk, "servicos-0-custo_hora": "0", "servicos-0-custo_adicional": "20",
                 "servicos-0-justificativa": "Custo adicional independente"}
        resposta = self.client.post(url, dados)
        self.assertContains(resposta, "Resultado da hipótese compartilhada")
        self.assertContains(resposta, "Qualidade das evidências")
        self.assertIsNone(resposta.context["resultado"]["qualidade_dados"]["score"])
        self.assertEqual(resposta.context["resultado"]["atual"]["media"], 30)
        dados["servicos-0-probabilidade_condicional"] = "0"
        resposta = self.client.post(url, dados)
        self.assertContains(resposta, "chance condicional")
        self.assertEqual(resposta.context["resultado"]["atual"]["media"], 10)
        dados.pop("sem_sobreposicao")
        self.assertNotContains(self.client.post(url, dados), "Resultado da hipótese compartilhada")
        sem = get_user_model().objects.create_user("sem-relacao-compartilhada")
        sem.user_permissions.add(*Permission.objects.filter(content_type__app_label="inventario", codename__in=["view_ativo", "view_cenariofinanceiro"]))
        self.autenticar(sem)
        self.assertEqual(self.client.post(url, dados).status_code, 403)

    def test_faixas_de_custo_e_probabilidade_usam_amostras_comuns(self):
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade
        c = self.salvar(probabilidade=Decimal("0.5"), custo_hora=Decimal("0"), custo_adicional=Decimal("100"))
        faixas = {"probabilidade": (0, 1), "custo_adicional": (0, 200)}
        r = analisar_sensibilidade(c, self.usuario, faixas, n=1000, seed=7)
        self.assertEqual(r, analisar_sensibilidade(c, self.usuario, faixas, n=1000, seed=7))
        self.assertEqual(r["media_base"], calcular_cenario(c, self.usuario, n=1000, seed=7)["atual"]["media"])
        prob, custo = r["faixas"]
        self.assertEqual((prob["media_min"], prob["media_max"]), (0, 100))
        self.assertEqual(custo["media_min"], 0)
        self.assertEqual(custo["media_max"], r["media_base"] * 2)
        self.assertEqual(c.probabilidade, Decimal("0.5"))
        self.assertEqual(c.custo_adicional, Decimal("100"))
        for intervalo in ({}, {"probabilidade": (.6, .9)}, {"probabilidade": (0, float("nan"))}, {"outro": (0, 1)}):
            with self.subTest(intervalo=intervalo), self.assertRaises(ValueError):
                analisar_sensibilidade(c, self.usuario, intervalo, n=100)
        with self.assertRaises(ValueError):
            analisar_sensibilidade(c, self.usuario, faixas, n=20001)

    def test_sensibilidade_global_analitica_inclui_interacao_e_extremos(self):
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade_global
        c = self.salvar(probabilidade=Decimal('0.5'), custo_hora=Decimal('0'), custo_adicional=Decimal('50'))
        r = analisar_sensibilidade_global(c, self.usuario, {'probabilidade': (0, 1), 'custo_adicional': (0, 100)})
        self.assertAlmostEqual(r['media_perdas_medias'], 25)
        self.assertAlmostEqual(r['variancia_perdas_medias'], 4375 / 9)
        fatores = {f['campo']: f for f in r['fatores']}
        self.assertAlmostEqual(fatores['probabilidade']['primeira_ordem'], 3 / 7)
        self.assertAlmostEqual(fatores['custo_adicional']['primeira_ordem'], 3 / 7)
        self.assertAlmostEqual(fatores['probabilidade']['total'], 4 / 7)
        self.assertAlmostEqual(fatores['custo_adicional']['total'], 4 / 7)
        self.assertEqual(fatores['custo_hora']['total'], 0)
        zero = analisar_sensibilidade_global(c, self.usuario, {'probabilidade': (.5, .5)})
        self.assertEqual(zero['variancia_perdas_medias'], 0)
        self.assertTrue(all(f['total'] is None for f in zero['fatores']))
        with self.assertRaises(ValueError):
            analisar_sensibilidade_global(c, self.usuario, {'probabilidade': (.6, 1)})
        with self.assertRaises(PermissionDenied):
            analisar_sensibilidade_global(c, get_user_model().objects.create_user('sem-sobol'), {'probabilidade': (0, 1)})

    def test_sensibilidade_global_media_analitica_confere_simulacao(self):
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade_global
        c = self.salvar(probabilidade=Decimal('1'), custo_hora=Decimal('1'), custo_adicional=Decimal('0'))
        r = analisar_sensibilidade_global(c, self.usuario, {'probabilidade': (1, 1)})
        simulado = calcular_cenario(c, self.usuario, n=100000, seed=7)
        self.assertAlmostEqual(r['media_perdas_medias'], simulado['atual']['media'], delta=.04)

    def test_indices_globais_conferem_estimativa_independente(self):
        import numpy as np
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade_global
        c = self.salvar(probabilidade=Decimal('.5'), custo_hora=Decimal('5'), custo_adicional=Decimal('50'))
        r = analisar_sensibilidade_global(c, self.usuario, {'probabilidade': (0, 1),
            'custo_hora': (0, 10), 'custo_adicional': (0, 100)})
        rng = np.random.default_rng(481)
        a = rng.random((200000, 3)) * [1, 10, 100]
        b = rng.random((200000, 3)) * [1, 10, 100]
        def perda(x):
            return x[:, 0] * (r['horas_esperadas'] * x[:, 1] + x[:, 2])
        ya, yb = perda(a), perda(b)
        variancia = np.var(np.concatenate((ya, yb)))
        for i, fator in enumerate(r['fatores']):
            misturado = a.copy()
            misturado[:, i] = b[:, i]
            y_ab = perda(misturado)
            primeira = np.mean(yb * (y_ab - ya)) / variancia
            total = np.mean((ya - y_ab)**2) / (2 * variancia)
            self.assertAlmostEqual(primeira, fator['primeira_ordem'], delta=.02)
            self.assertAlmostEqual(total, fator['total'], delta=.02)

    def test_sensibilidade_global_interface_explica_hipoteses(self):
        c = self.salvar()
        dados = {'origem': 'Hipótese sintética', 'probabilidade_min': '0.1', 'probabilidade_max': '0.8',
                 'n': 100, 'seed': 42, 'acao': 'global'}
        resposta = self.client.post(f'/cenarios-financeiros/{c.pk}/sensibilidade/', dados)
        self.assertContains(resposta, 'Sensibilidade conjunta da perda média')
        self.assertContains(resposta, 'uniformes independentes')
        self.assertContains(resposta, 'não a dispersão das perdas individuais')
        self.assertContains(resposta, 'Grupos com proveniência declarada')
        self.assertContains(resposta, 'Sem declaração: Probabilidade, Duração, Custos')
        self.assertIsNotNone(resposta.context['resultado_global'])

    def test_sensibilidade_global_exporta_e_guarda_sem_sorteios(self):
        import json
        from inventario.aplicacao.cenario_financeiro import comparar_rastreabilidade_sensibilidade
        from inventario.models import ExecucaoSensibilidade
        c = self.salvar()
        url = f'/cenarios-financeiros/{c.pk}/sensibilidade/'
        dados = {'origem': 'Faixas sintéticas', 'probabilidade_min': '0.1', 'probabilidade_max': '0.8'}
        resposta = self.client.post(url, {**dados, 'acao': 'global_exportar'})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta['Cache-Control'], 'no-store')
        documento = json.loads(resposta.content)
        self.assertEqual(documento['tipo_analise'], 'global')
        self.assertIn('proveniencia_grupos', [x['codigo'] for x in documento['resultado']['qualidade_dados']['componentes']])
        self.assertEqual(documento['resultado']['estado_fontes'], 'sem_alteracao_detectada')
        self.assertEqual(len(documento['resultado']['fontes_antes_sha256']), 4)
        self.assertEqual(documento['resultado']['estado_funcoes'], 'sem_alteracao_detectada')
        self.assertEqual(len(documento['resultado']['funcoes_antes_sha256']), 3)
        self.assertEqual(documento['origem_faixas_declarada'], 'Faixas sintéticas')
        self.assertTrue(all(comparar_rastreabilidade_sensibilidade(documento).values()))
        anterior_ambiente = json.loads(json.dumps(documento))
        anterior_ambiente['resultado'].pop('ambiente_calculo_antes')
        self.assertFalse(comparar_rastreabilidade_sensibilidade(anterior_ambiente)['ambiente_calculo'])
        divergente = json.loads(json.dumps(documento))
        divergente['resultado']['ambiente_calculo_depois']['arquitetura'] = 'outra-arquitetura'
        self.assertFalse(comparar_rastreabilidade_sensibilidade(divergente)['ambiente_calculo'])
        with patch('inventario.matematica.sensibilidade_global.decompor_media', lambda *_: {}):
            self.assertFalse(comparar_rastreabilidade_sensibilidade(documento)['funcoes'])
        anterior = json.loads(json.dumps(documento))
        anterior['resultado'].pop('funcoes_antes_sha256')
        self.assertFalse(comparar_rastreabilidade_sensibilidade(anterior)['funcoes'])
        copia = json.loads(json.dumps(documento))
        copia['resultado']['fontes_depois_sha256']['inventario/matematica/sensibilidade_global.py'] = '0' * 64
        self.assertFalse(comparar_rastreabilidade_sensibilidade(copia)['arquivos'])
        copia['resultado']['versao_modelo'] = 'modelo-desconhecido'
        with self.assertRaises(ValueError):
            comparar_rastreabilidade_sensibilidade(copia)
        self.assertEqual(self.client.post(url, {**dados, 'acao': 'global_guardar'}).status_code, 302)
        registro = ExecucaoSensibilidade.objects.get(cenario=c)
        self.assertEqual(registro.documento['tipo_analise'], 'global')
        self.assertEqual(registro.documento['resultado']['fatores'], documento['resultado']['fatores'])
        download = self.client.get(reverse('cenario_financeiro_sensibilidade_baixar', args=[c.pk, registro.pk]))
        self.assertEqual(json.loads(download.content)['tipo_analise'], 'global')
        self.assertIn('sauron-sensibilidade-global.json', download['Content-Disposition'])
        self.assertTrue(RegistroAuditoria.objects.filter(acao='SIMULAR_SENSIBILIDADE',
            detalhes__tipo='global', entidade_id=str(c.pk)).exists())
        leitor = get_user_model().objects.create_user('leitor-sobol')
        leitor.user_permissions.add(*Permission.objects.filter(content_type__app_label='inventario',
            codename__in=['view_ativo', 'view_cenariofinanceiro']))
        self.autenticar(leitor)
        self.assertEqual(self.client.post(url, {**dados, 'acao': 'global_guardar'}).status_code, 403)

    def test_sensibilidade_formulario_e_acesso(self):
        c = self.salvar()
        url = f"/cenarios-financeiros/{c.pk}/sensibilidade/"
        dados = {"origem": "Estimativa sintética", "probabilidade_min": "0.1", "probabilidade_max": "0.8", "n": 100, "seed": 42}
        r = self.client.post(url, dados)
        self.assertContains(r, "Resultado por premissa")
        self.assertContains(r, "Rastreabilidade do cálculo")
        self.assertContains(r, "Qualidade das evidências")
        self.assertIsNone(r.context["resultado"]["qualidade_dados"]["score"])
        self.assertEqual(r.context["resultado"]["faixas"][0]["campo"], "probabilidade")
        dados["probabilidade_min"] = "0.6"
        self.assertContains(self.client.post(url, dados), "deve incluir o valor original")
        dados["probabilidade_min"] = ""
        self.assertContains(self.client.post(url, dados), "Informe mínimo e máximo")
        sem = get_user_model().objects.create_user("sem-sensibilidade")
        self.autenticar(sem)
        self.assertEqual(self.client.post(url, dados).status_code, 403)
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(url).url, "/mfa/")

    def test_exportacao_da_sensibilidade_registra_premissas_e_permite_recalculo(self):
        from hashlib import sha256
        import json
        from pathlib import Path
        from types import SimpleNamespace
        from django.conf import settings
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade
        from inventario.matematica.cenario_financeiro import simular_interrupcao
        c = self.salvar()
        url = f"/cenarios-financeiros/{c.pk}/sensibilidade/"
        dados = {"origem": "Hipótese do laboratório", "probabilidade_min": "0.1",
                 "probabilidade_max": "0.8", "n": 1000, "seed": 7, "acao": "exportar"}
        resposta = self.client.post(url, dados)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Cache-Control"], "no-store")
        self.assertIn('attachment;', resposta['Content-Disposition'])
        documento = json.loads(resposta.content)
        self.assertEqual(documento["formato"], "sauron.sensibilidade-exportacao/1")
        self.assertEqual(Decimal(documento["premissas"]["probabilidade"]), c.probabilidade)
        self.assertEqual(documento["origem_faixas_declarada"], "Hipótese do laboratório")
        self.assertEqual(documento["resultado"]["modelo_base"], "sauron.interrupcao/30d-v2")
        rastreio = documento['resultado']['rastreabilidade_calculo']
        self.assertEqual(rastreio['estado_arquivos'], 'sem_alteracao_detectada')
        self.assertEqual(rastreio['arquivos_antes'], rastreio['arquivos_depois'])
        self.assertEqual(rastreio['estado_funcoes'], 'sem_alteracao_detectada')
        self.assertEqual(rastreio['funcoes_antes_sha256'], rastreio['funcoes_depois_sha256'])
        self.assertTrue(all(len(h) == 64 for h in rastreio['funcoes_antes_sha256'].values()))
        codigo = documento['ambiente']['codigo_em_disco']
        self.assertTrue(codigo['completo'])
        self.assertEqual(len(codigo['arquivos_sha256']), 3)
        self.assertTrue(all(len(h) == 64 for h in codigo['arquivos_sha256'].values()))
        caminho = 'inventario/matematica/cenario_financeiro.py'
        self.assertEqual(codigo['arquivos_sha256'][caminho], sha256((Path(settings.BASE_DIR) / caminho).read_bytes()).hexdigest())
        self.assertIn('não provam o código carregado', codigo['limite'])
        self.assertIn("não foi verificada", documento["aviso"])
        faixas = {item['campo']: (item['minimo'], item['maximo']) for item in documento['resultado']['faixas']}
        repetido = analisar_sensibilidade(c, self.usuario, faixas,
            n=documento['resultado']['n'], seed=documento['resultado']['seed'])
        self.assertEqual(documento['resultado']['media_base'], repetido['media_base'])
        self.assertEqual(documento['resultado']['faixas'], repetido['faixas'])
        base_exportada = SimpleNamespace(**documento['premissas'])
        base_recalculada = simular_interrupcao(base_exportada, n=documento['resultado']['n'],
                                               seed=documento['resultado']['seed'])
        self.assertEqual(base_recalculada['atual']['media'], documento['resultado']['media_base'])
        self.assertEqual(CenarioFinanceiro.objects.count(), 1)

        sem = get_user_model().objects.create_user("sem-exportacao")
        self.autenticar(sem)
        self.assertEqual(self.client.post(url, dados).status_code, 403)

    def test_identificacao_de_codigo_ausente_e_explicita(self):
        from pathlib import Path
        from unittest.mock import patch
        from inventario.aplicacao.cenario_financeiro import identificar_fontes_sensibilidade
        with patch.object(Path, 'read_bytes', side_effect=OSError('indisponível')):
            resultado = identificar_fontes_sensibilidade()
        self.assertFalse(resultado['completo'])
        self.assertTrue(all(valor is None for valor in resultado['arquivos_sha256'].values()))

    def test_rastreabilidade_registra_alteracao_ou_indisponibilidade_durante_calculo(self):
        from unittest.mock import patch
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade
        c = self.salvar()
        normal = {'completo': True, 'arquivos_sha256': {'modelo.py': 'a' * 64}}
        alterado = {'completo': True, 'arquivos_sha256': {'modelo.py': 'b' * 64}}
        ausente = {'completo': False, 'arquivos_sha256': {'modelo.py': None}}
        caminho = 'inventario.aplicacao.cenario_financeiro.identificar_fontes_sensibilidade'
        for antes, depois, esperado in ((normal, normal, 'sem_alteracao_detectada'),
                                       (normal, alterado, 'alteracao_detectada'),
                                       (normal, ausente, 'indisponivel')):
            with self.subTest(estado=esperado), patch(caminho, side_effect=[antes, depois]):
                resultado = analisar_sensibilidade(c, self.usuario, {'probabilidade': (0, 1)}, n=100, seed=42)
                registro = resultado['rastreabilidade_calculo']
                self.assertEqual(registro['estado_arquivos'], esperado)
                self.assertEqual(registro['arquivos_antes'], antes['arquivos_sha256'])
                self.assertEqual(registro['arquivos_depois'], depois['arquivos_sha256'])
                self.assertTrue(registro['python'])
                self.assertTrue(registro['numpy'])
                self.assertIn('não identificam o código carregado', registro['limite'])

    def test_interface_avisa_quando_fontes_mudam_durante_analise(self):
        c = self.salvar()
        antes = {'completo': True, 'arquivos_sha256': {'modelo.py': 'a' * 64}}
        depois = {'completo': True, 'arquivos_sha256': {'modelo.py': 'b' * 64}}
        dados = {'origem': 'Hipótese', 'probabilidade_min': '0.1', 'probabilidade_max': '0.8',
                 'n': 100, 'seed': 42}
        with patch('inventario.aplicacao.cenario_financeiro.identificar_fontes_sensibilidade',
                   side_effect=[antes, depois]):
            resposta = self.client.post(f'/cenarios-financeiros/{c.pk}/sensibilidade/', dados)
        self.assertContains(resposta, 'Alteração detectada nos arquivos observados')
        self.assertContains(resposta, 'repita a análise em ambiente estável')

    def test_rastreabilidade_funcoes_detecta_mudanca_e_ausencia(self):
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade, identificar_funcoes_sensibilidade
        c = self.salvar()
        atual = identificar_funcoes_sensibilidade()
        self.assertTrue(all(atual.values()))
        self.assertEqual(atual, identificar_funcoes_sensibilidade())
        def simulador_alternativo():
            return 42
        with patch('inventario.aplicacao.cenario_financeiro.simular_interrupcao', simulador_alternativo):
            substituido = identificar_funcoes_sensibilidade()
        self.assertNotEqual(atual['simular_interrupcao'], substituido['simular_interrupcao'])
        self.assertIsNone(substituido['pert'])
        alterado = {**atual, 'pert': 'a' * 64}
        ausente = {**atual, 'pert': None}
        caminho = 'inventario.aplicacao.cenario_financeiro.identificar_funcoes_sensibilidade'
        for depois, esperado in ((alterado, 'alteracao_detectada'), (ausente, 'indisponivel')):
            with self.subTest(estado=esperado), patch(caminho, side_effect=[atual, depois]):
                resultado = analisar_sensibilidade(c, self.usuario, {'probabilidade': (0, 1)}, n=100, seed=42)
            self.assertEqual(resultado['rastreabilidade_calculo']['estado_funcoes'], esperado)

    def test_comando_compara_ambiente_sem_expor_premissas(self):
        from io import StringIO
        import json
        import os
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from django.core.management.base import CommandError
        from django.core.serializers.json import DjangoJSONEncoder
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade, exportacao_sensibilidade
        c = self.salvar()
        resultado = analisar_sensibilidade(c, self.usuario, {'probabilidade': (0, 1)}, n=100, seed=42)
        documento = exportacao_sensibilidade(c, resultado, 'origem sensível')
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / 'analise.json'
            caminho.write_text(json.dumps(documento, cls=DjangoJSONEncoder), encoding='utf-8')
            saida = StringIO()
            call_command('verificar_ambiente_sensibilidade', str(caminho), stdout=saida)
            self.assertIn('funcoes: compatível', saida.getvalue())
            self.assertNotIn('origem sensível', saida.getvalue())
            original = caminho.read_text(encoding='utf-8')
            legado = json.loads(original)
            legado.pop('tipo_analise')
            caminho.write_text(json.dumps(legado), encoding='utf-8')
            call_command('verificar_ambiente_sensibilidade', str(caminho), stdout=StringIO())
            for sufixo in (', "ambiente": {}}', ', "extra": NaN}', ', "extra": 1e400}',
                           ', "extra": {"x": 1, "x": 2}}'):
                with self.subTest(sufixo=sufixo):
                    caminho.write_text(original[:-1] + sufixo, encoding='utf-8')
                    with self.assertRaises(CommandError):
                        call_command('verificar_ambiente_sensibilidade', str(caminho), stdout=StringIO())
            for campo, valor in (('versao_modelo', 'outro-modelo'), ('modelo_base', 'modelo-desconhecido'),
                                 ('n', True), ('seed', -1)):
                with self.subTest(campo=campo):
                    modificado = json.loads(original)
                    modificado['resultado'][campo] = valor
                    caminho.write_text(json.dumps(modificado), encoding='utf-8')
                    with self.assertRaises(CommandError):
                        call_command('verificar_ambiente_sensibilidade', str(caminho), stdout=StringIO())
            from inventario.infraestrutura.identidade_implantacao import identidade_implantacao
            declaracoes = {'SAURON_REVISAO_DECLARADA': 'a' * 40,
                           'SAURON_IMAGEM_SHA256_DECLARADO': 'sha256:' + 'b' * 64}
            with patch.dict(os.environ, declaracoes):
                documento['ambiente']['implantacao_observada'] = identidade_implantacao()
                caminho.write_text(json.dumps(documento, cls=DjangoJSONEncoder), encoding='utf-8')
                saida = StringIO()
                call_command('verificar_ambiente_sensibilidade', str(caminho), implantacao=True, stdout=saida)
                self.assertIn('implantacao_migracoes: compatível', saida.getvalue())
                self.assertNotIn('origem sensível', saida.getvalue())
                documento['ambiente']['implantacao_observada']['revisao_declarada'] = 'c' * 40
                caminho.write_text(json.dumps(documento, cls=DjangoJSONEncoder), encoding='utf-8')
                with self.assertRaises(CommandError):
                    call_command('verificar_ambiente_sensibilidade', str(caminho), implantacao=True, stdout=StringIO())
            documento['resultado']['rastreabilidade_calculo']['funcoes_depois_sha256']['pert'] = '0' * 64
            caminho.write_text(json.dumps(documento, cls=DjangoJSONEncoder), encoding='utf-8')
            with self.assertRaises(CommandError):
                call_command('verificar_ambiente_sensibilidade', str(caminho), stdout=StringIO())
            caminho.write_text(json.dumps({'formato': documento['formato'], 'resultado': {}}), encoding='utf-8')
            with self.assertRaises(CommandError):
                call_command('verificar_ambiente_sensibilidade', str(caminho), stdout=StringIO())
            caminho.write_text('{', encoding='utf-8')
            with self.assertRaises(CommandError):
                call_command('verificar_ambiente_sensibilidade', str(caminho), stdout=StringIO())

    def test_guardar_sensibilidade_preserva_retrato_e_restringe_escrita(self):
        import json
        from inventario.models import ExecucaoSensibilidade, RegistroAuditoria
        c = self.salvar()
        url = f"/cenarios-financeiros/{c.pk}/sensibilidade/"
        dados = {"origem": "Hipótese versionada", "probabilidade_min": "0.1",
                 "probabilidade_max": "0.8", "n": 100, "seed": 42, "acao": "guardar"}
        self.assertEqual(self.client.post(url, dados).status_code, 302)
        registro = ExecucaoSensibilidade.objects.get(cenario=c)
        self.assertEqual(registro.documento['origem_faixas_declarada'], 'Hipótese versionada')
        self.assertEqual(registro.documento['resultado']['rastreabilidade_calculo']['estado_arquivos'],
                         'sem_alteracao_detectada')
        self.assertTrue(RegistroAuditoria.objects.filter(acao='SIMULAR_SENSIBILIDADE',
            entidade='CenarioFinanceiro', entidade_id=str(c.pk), usuario=self.usuario).exists())
        CenarioFinanceiro.objects.filter(pk=c.pk).update(custo_hora=9999)
        resposta = self.client.get(url)
        self.assertContains(resposta, f'Baixar análise #{registro.pk}')
        download = self.client.get(reverse('cenario_financeiro_sensibilidade_baixar', args=[c.pk, registro.pk]))
        self.assertEqual(download['Cache-Control'], 'no-store')
        self.assertEqual(Decimal(json.loads(download.content)['premissas']['custo_hora']), c.custo_hora)
        self.assertEqual(self.client.get(reverse('cenario_financeiro_sensibilidade_baixar', args=[c.pk+999, registro.pk])).status_code, 404)
        leitor = get_user_model().objects.create_user('leitor-financeiro')
        leitor.user_permissions.add(*Permission.objects.filter(content_type__app_label='inventario',
            codename__in=['view_ativo', 'view_cenariofinanceiro']))
        self.autenticar(leitor)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(reverse('cenario_financeiro_sensibilidade_baixar', args=[c.pk, registro.pk])).status_code, 200)
        self.assertEqual(self.client.post(url, dados).status_code, 403)
        self.assertEqual(ExecucaoSensibilidade.objects.count(), 1)

    def test_guardar_recusa_cenario_alterado_apos_calculo(self):
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade, guardar_sensibilidade
        from inventario.models import ExecucaoSensibilidade
        c = self.salvar()
        resultado = analisar_sensibilidade(c, self.usuario, {'probabilidade': (0, 1)}, n=100, seed=42)
        CenarioFinanceiro.objects.filter(pk=c.pk).update(custo_hora=9999)
        with self.assertRaisesMessage(ValueError, 'cenário mudou'):
            guardar_sensibilidade(c, resultado, 'Hipótese de teste', self.usuario)
        self.assertFalse(ExecucaoSensibilidade.objects.exists())

    def test_papeis_padrao_restringem_contexto_financeiro(self):
        call_command("configurar_grupos", verbosity=0)
        for nome in ("Operadores", "Auditores"):
            self.assertFalse(Group.objects.get(name=nome).permissions.filter(content_type__model="cenariofinanceiro").exists())
        self.assertTrue(Group.objects.get(name="Gerentes").permissions.filter(codename="view_cenariofinanceiro").exists())
