"""Interface independente para cenários financeiros com premissas explícitas."""
from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade, analisar_sensibilidade_global, calcular_cenario, calcular_compartilhado, criar_cenario, exportacao_sensibilidade, guardar_sensibilidade
from inventario.infraestrutura.limite_simulacoes import LimiteSimulacoes
from inventario.models import Ativo, CenarioFinanceiro, ExecucaoSensibilidade
from inventario.models.cenario_financeiro import CONFIANCA_PREMISSAS, GRUPOS_PREMISSAS
from inventario.web.paginacao import paginar
from inventario.web.contexto_navegacao import ativo_sugerido

ERRO_PREMISSAS = 'Não foi possível validar as premissas do cenário; revise os dados registrados.'


class CenarioForm(forms.ModelForm):
    class Meta:
        model = CenarioFinanceiro
        exclude = ("criado_por", "criado_em", "proveniencia_premissas")
        widgets = {"data_referencia": forms.DateInput(attrs={"type": "date"})}
        labels = {"probabilidade": "Probabilidade hipotética em 30 dias (0 a 1)",
                  "probabilidade_apos": "Hipótese após controle (0 a 1, opcional)",
                  "horas_min": "Duração mínima (horas)", "horas_moda": "Duração mais provável (horas)",
                  "horas_max": "Duração máxima (horas)", "custo_hora": "Perda incremental por hora (R$)",
                  "custo_adicional": "Custo adicional por incidente (R$)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for chave, nome in GRUPOS_PREMISSAS.items():
            self.fields[f'{chave}_origem'] = forms.CharField(label=f'{nome}: origem e justificativa', max_length=300, required=False)
            self.fields[f'{chave}_qualidade'] = forms.ChoiceField(label=f'{nome}: tipo', choices=[('', 'Não informado'), *CenarioFinanceiro.QUALIDADE], required=False)
            self.fields[f'{chave}_confianca'] = forms.ChoiceField(label=f'{nome}: confiança declarada', choices=[('', 'Selecione'), *CONFIANCA_PREMISSAS], required=False)
            self.fields[f'{chave}_responsavel'] = forms.CharField(label=f'{nome}: responsável pela informação', max_length=120, required=False)
            self.fields[f'{chave}_data'] = forms.DateField(label=f'{nome}: data de referência', widget=forms.DateInput(attrs={'type': 'date'}), required=False)

    def clean(self):
        dados = super().clean()
        proveniencias = {}
        for chave, nome in GRUPOS_PREMISSAS.items():
            valores = {campo: dados.get(f'{chave}_{campo}') for campo in ('origem', 'qualidade', 'confianca', 'responsavel', 'data')}
            if any(valores.values()):
                if not all(valores.values()):
                    self.add_error(None, f'{nome}: preencha origem, tipo, confiança, responsável e data ou deixe todo o grupo vazio.')
                    continue
                from django.utils import timezone
                if valores['data'] > timezone.localdate():
                    self.add_error(f'{chave}_data', 'A data não pode estar no futuro.')
                    continue
                valores['data'] = valores['data'].isoformat()
                proveniencias[chave] = valores
        self.instance.proveniencia_premissas = proveniencias
        return dados


class SimulacaoForm(forms.Form):
    n = forms.IntegerField(label="Quantidade de simulações", min_value=100, max_value=100000, initial=20000)
    seed = forms.IntegerField(label="Semente", min_value=0, max_value=2**32 - 1, initial=42)
    limite = forms.DecimalField(label="Limiar de perda em R$ (opcional)", min_value=0, max_value=10**15, required=False)


class SimulacaoComSecundariaForm(SimulacaoForm):
    chance_secundaria = forms.DecimalField(label="Chance de perda secundária quando ocorrer o evento (0 a 1)", min_value=0, max_value=1, required=False)
    secundaria_min = forms.DecimalField(label="Perda secundária mínima (R$)", min_value=0, max_value=10**12, required=False)
    secundaria_moda = forms.DecimalField(label="Perda secundária mais provável (R$)", min_value=0, max_value=10**12, required=False)
    secundaria_max = forms.DecimalField(label="Perda secundária máxima (R$)", min_value=0, max_value=10**12, required=False)
    secundaria_origem = forms.CharField(label="Origem ou justificativa da hipótese secundária", max_length=300, required=False)
    secundaria_sem_sobreposicao = forms.BooleanField(label="Confirmo que a perda secundária não repete custos já informados.", required=False)

    def clean(self):
        dados = super().clean()
        campos = ("chance_secundaria", "secundaria_min", "secundaria_moda", "secundaria_max")
        valores = [dados.get(campo) for campo in campos]
        houve_entrada = any(valor is not None for valor in valores) or bool(dados.get("secundaria_origem")) or bool(dados.get("secundaria_sem_sobreposicao"))
        if houve_entrada:
            if any(valor is None for valor in valores) or not dados.get("secundaria_origem") or not dados.get("secundaria_sem_sobreposicao"):
                raise forms.ValidationError("Para perda secundária, informe chance, três valores, origem e confirme que não há sobreposição.")
            if not valores[1] < valores[2] < valores[3]:
                raise forms.ValidationError("Perda secundária exige mínimo < mais provável < máximo.")
            dados["secundaria"] = dict(zip(("probabilidade", "minimo", "moda", "maximo"), map(float, valores)))
        else:
            dados["secundaria"] = None
        return dados


class DependenciasForm(forms.Form):
    escopo = forms.CharField(label="Escopo exato das relações de negócio", max_length=200, strip=True)


class CompartilhadoForm(SimulacaoForm, DependenciasForm):
    sem_sobreposicao = forms.BooleanField(label="Confirmo que os custos informados são incrementais e não duplicam outras perdas.")


class ImpactoForm(forms.Form):
    ativo = forms.ModelChoiceField(label="Serviço dependente", queryset=Ativo.objects.exclude(status__in=["INATIVO", "BAIXADO"]))
    custo_hora = forms.DecimalField(label="Custo incremental por hora (R$)", min_value=0, max_value=1000000000, decimal_places=2)
    custo_adicional = forms.DecimalField(label="Custo adicional único (R$)", min_value=0, max_value=1000000000000, decimal_places=2)
    probabilidade_condicional = forms.DecimalField(label="Chance de afetar este serviço se a causa ocorrer (0 a 1)",
        min_value=0, max_value=1, required=False, help_text="Premissa informada; em branco significa 1. Não é calculada pelo grafo nem pelo EPSS.")
    justificativa = forms.CharField(label="Origem ou justificativa dos custos", max_length=300)


ImpactosFormSet = forms.formset_factory(ImpactoForm, extra=3, max_num=10, absolute_max=10, validate_max=True)


class SensibilidadeForm(forms.Form):
    origem = forms.CharField(label="Origem ou justificativa das faixas", max_length=300)
    probabilidade_min = forms.DecimalField(label="Probabilidade mínima (0 a 1)", min_value=0, max_value=1, required=False)
    probabilidade_max = forms.DecimalField(label="Probabilidade máxima (0 a 1)", min_value=0, max_value=1, required=False)
    custo_hora_min = forms.DecimalField(label="Custo por hora mínimo (R$)", min_value=0, max_value=1000000000, required=False)
    custo_hora_max = forms.DecimalField(label="Custo por hora máximo (R$)", min_value=0, max_value=1000000000, required=False)
    custo_adicional_min = forms.DecimalField(label="Custo adicional mínimo (R$)", min_value=0, max_value=1000000000000, required=False)
    custo_adicional_max = forms.DecimalField(label="Custo adicional máximo (R$)", min_value=0, max_value=1000000000000, required=False)
    n = forms.IntegerField(label="Simulações por variação", min_value=100, max_value=20000, initial=10000)
    seed = forms.IntegerField(label="Semente", min_value=0, max_value=2**32-1, initial=42)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.is_bound and self.data.get('acao') in ('global', 'global_exportar', 'global_guardar'):
            self.fields['n'].required = False
            self.fields['seed'].required = False

    def clean(self):
        dados = super().clean()
        faixas = {}
        for nome in ("probabilidade", "custo_hora", "custo_adicional"):
            baixo, alto = dados.get(nome + "_min"), dados.get(nome + "_max")
            if (baixo is None) != (alto is None):
                raise forms.ValidationError("Informe mínimo e máximo para cada faixa escolhida.")
            if baixo is not None:
                faixas[nome] = (baixo, alto)
        if not faixas:
            raise forms.ValidationError("Informe ao menos uma faixa completa.")
        dados["faixas"] = faixas
        return dados


@require_GET
def lista(request):
    return render(request, "inventario/cenarios_financeiros.html",
                  paginar(CenarioFinanceiro.objects.select_related("ativo", "criado_por"), request))


@require_http_methods(["GET", "POST"])
def novo(request):
    ativo, contexto_invalido = ativo_sugerido(request)
    form = CenarioForm(request.POST or None, initial={'ativo': ativo} if ativo else None)
    if request.method == "POST" and form.is_valid():
        cenario = criar_cenario(form.save(commit=False), request.user)
        messages.success(request, "Cenário registrado. Suas premissas não são previsão de perda.")
        return redirect("cenario_financeiro_detalhe", pk=cenario.pk)
    return render(request, "inventario/cenario_financeiro_form.html", {"form": form, 'contexto_invalido': contexto_invalido})


@require_http_methods(["GET", "POST"])
def detalhe(request, pk):
    cenario = get_object_or_404(CenarioFinanceiro.objects.select_related("ativo", "criado_por"), pk=pk)
    form = SimulacaoComSecundariaForm(request.POST or None)
    resultado = None
    status = 200
    if request.method == "POST" and form.is_valid():
        dados = form.cleaned_data
        try:
            resultado = calcular_cenario(cenario, request.user, n=dados["n"], seed=dados["seed"],
                                          limite=float(dados["limite"]) if dados["limite"] is not None else None,
                                          secundaria=dados["secundaria"])
            if dados["secundaria"] is not None:
                resultado["origem_secundaria"] = dados["secundaria_origem"]
                resultado["premissas_secundarias"] = dados["secundaria"]
        except LimiteSimulacoes:
            form.add_error(None, "Há muitas simulações em andamento. Tente novamente em alguns segundos.")
            status = 429
        except ValidationError:
            form.add_error(None, ERRO_PREMISSAS)
        except ValueError as erro:
            form.add_error(None, str(erro))
        if resultado:
            resultado["frequencia_percentual"] = 100 * resultado["atual"]["probabilidade_perda"]
            if resultado["excedencia"] is not None:
                resultado["excedencia_percentual"] = 100 * resultado["excedencia"]
    return render(request, "inventario/cenario_financeiro_detalhe.html",
                  {"cenario": cenario, "form": form, "resultado": resultado}, status=status)


@require_GET
def dependencias(request, pk):
    from inventario.aplicacao.relacoes import analisar_relacoes
    cenario = get_object_or_404(CenarioFinanceiro.objects.select_related("ativo"), pk=pk)
    form = DependenciasForm(request.GET if request.GET else None)
    resultado = None
    if form.is_bound and form.is_valid():
        try:
            resultado = analisar_relacoes(request.user, tipo="NEGOCIO", escopo=form.cleaned_data["escopo"],
                                           origem=cenario.ativo_id, limite=20)
            nomes = dict(Ativo.objects.filter(pk__in=[item["id"] for item in resultado["itens"]]).values_list("pk", "nome"))
            for item in resultado["itens"]:
                item["nome"] = nomes.get(item["id"], "Ativo não disponível")
        except ValueError as erro:
            form.add_error(None, str(erro))
    return render(request, "inventario/cenario_financeiro_dependencias.html",
                  {"cenario": cenario, "form": form, "resultado": resultado})


@require_http_methods(["GET", "POST"])
def compartilhado(request, pk):
    cenario = get_object_or_404(CenarioFinanceiro.objects.select_related("ativo"), pk=pk)
    dados = request.POST if request.method == "POST" else None
    form, linhas = CompartilhadoForm(dados), ImpactosFormSet(dados, prefix="servicos")
    resultado = None
    status = 200
    if request.method == "POST" and form.is_valid() and linhas.is_valid():
        impactos = [{"ativo_id": item["ativo"].pk, "custo_hora": item["custo_hora"],
                     "custo_adicional": item["custo_adicional"], "justificativa": item["justificativa"],
                     "probabilidade_condicional": item["probabilidade_condicional"] if item["probabilidade_condicional"] is not None else 1}
                    for item in linhas.cleaned_data if item]
        valores = form.cleaned_data
        try:
            resultado = calcular_compartilhado(cenario, request.user, valores["escopo"], impactos,
                valores["sem_sobreposicao"], n=valores["n"], seed=valores["seed"],
                limite=float(valores["limite"]) if valores["limite"] is not None else None)
            nomes = dict(Ativo.objects.filter(pk__in=[item["ativo_id"] for item in impactos]).values_list("pk", "nome"))
            for item in resultado["custos_servicos"]:
                item["nome"] = nomes.get(item["ativo_id"], "Ativo não disponível")
        except LimiteSimulacoes:
            form.add_error(None, "Há muitas simulações em andamento. Tente novamente em alguns segundos.")
            status = 429
        except ValidationError:
            form.add_error(None, ERRO_PREMISSAS)
        except ValueError as erro:
            form.add_error(None, str(erro))
    return render(request, "inventario/cenario_financeiro_compartilhado.html",
                  {"cenario": cenario, "form": form, "linhas": linhas, "resultado": resultado}, status=status)


@require_http_methods(["GET", "POST"])
def sensibilidade(request, pk):
    cenario = get_object_or_404(CenarioFinanceiro.objects.select_related("ativo"), pk=pk)
    form = SensibilidadeForm(request.POST or None)
    resultado, resultado_global, status = None, None, 200
    if request.method == "POST" and request.POST.get("acao") in ("guardar", "global_guardar") and not request.user.has_perm("inventario.add_cenariofinanceiro"):
        raise PermissionDenied
    if request.method == "POST" and form.is_valid():
        valores = form.cleaned_data
        try:
            if request.POST.get('acao') in ('global', 'global_exportar', 'global_guardar'):
                resultado_global = analisar_sensibilidade_global(cenario, request.user, valores['faixas'])
            else:
                resultado = analisar_sensibilidade(cenario, request.user, valores["faixas"], n=valores["n"], seed=valores["seed"])
        except LimiteSimulacoes:
            form.add_error(None, "Há muitas simulações em andamento. Tente novamente em alguns segundos.")
            status = 429
        except ValidationError:
            form.add_error(None, ERRO_PREMISSAS)
        except ValueError as erro:
            form.add_error(None, str(erro))
        calculado = resultado_global if request.POST.get('acao') in ('global_exportar', 'global_guardar') else resultado
        if calculado and request.POST.get("acao") in ("exportar", "global_exportar"):
            import json
            dados = exportacao_sensibilidade(cenario, calculado, valores["origem"])
            resposta = HttpResponse(json.dumps(dados, cls=DjangoJSONEncoder, ensure_ascii=False,
                                               allow_nan=False, indent=2), content_type="application/json; charset=utf-8")
            nome = 'sauron-sensibilidade-global.json' if resultado_global else 'sauron-sensibilidade.json'
            resposta["Content-Disposition"] = f'attachment; filename="{nome}"'
            resposta["Cache-Control"] = "no-store"
            resposta["X-Content-Type-Options"] = "nosniff"
            return resposta
        if calculado and request.POST.get("acao") in ("guardar", "global_guardar"):
            try:
                guardar_sensibilidade(cenario, calculado, valores["origem"], request.user)
            except ValueError as erro:
                form.add_error(None, str(erro))
            else:
                messages.success(request, "Análise guardada com as premissas e faixas declaradas.")
                return redirect("cenario_financeiro_sensibilidade", pk=pk)
    resposta = render(request, "inventario/cenario_financeiro_sensibilidade.html",
                      {"cenario": cenario, "form": form, "resultado": resultado, "resultado_global": resultado_global,
                       "execucoes": cenario.execucoes_sensibilidade.select_related("criado_por")[:10]}, status=status)
    resposta["Cache-Control"] = "no-store"
    return resposta


@require_GET
def baixar_sensibilidade(request, pk, execucao_id):
    import json
    registro = get_object_or_404(ExecucaoSensibilidade, pk=execucao_id, cenario_id=pk)
    resposta = HttpResponse(json.dumps(registro.documento, ensure_ascii=False, allow_nan=False, indent=2),
                            content_type="application/json; charset=utf-8")
    nome = ('sauron-sensibilidade-global.json' if registro.documento.get('tipo_analise') == 'global'
            else 'sauron-sensibilidade.json')
    resposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    resposta["Cache-Control"] = "no-store"
    resposta["X-Content-Type-Options"] = "nosniff"
    return resposta
