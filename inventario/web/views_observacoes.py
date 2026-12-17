from django import forms
from django.conf import settings
from django.contrib import messages
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, IntegrityError
from django.db.models import OuterRef, Subquery
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from inventario.aplicacao.observacoes import importar, preparar, registrar_falha, revisar
from inventario.aplicacao.contratos_observacoes import PERFIS
from inventario.aplicacao.retencao_observacoes import alterar_retencao, corte_retencao, visiveis
from inventario.dominio.observacoes import FORMATOS, LIMITE_BYTES
from inventario.models import Ativo, ObservacaoImportada, PoliticaRetencaoObservacoes, ReconciliacaoObservacao, RevisaoObservacao
from inventario.web.paginacao import paginar


class ImportacaoForm(forms.Form):
    formato = forms.ChoiceField(choices=[(x, x.replace("_", " ").upper()) for x in FORMATOS], label="Formato do arquivo")
    fonte = forms.CharField(max_length=120, label="Identidade da fonte", help_text="Um identificador estável, sem URL, e-mail ou credenciais.")
    versao = forms.CharField(max_length=120, label="Versão da fonte", help_text="Versão declarada do exportador ou perfil, sem segredos.")
    observado_em = forms.CharField(max_length=40, label="Data observada com fuso", help_text="Exemplo: 2026-11-20T14:30:00-03:00. Para Wazuh, informe a data da coleta; cada alerta mantém a data original.")
    confianca = forms.ChoiceField(choices=ObservacaoImportada.CONFIANCAS, label="Confiança declarada")
    arquivo = forms.FileField(label="Arquivo offline (até 2 MiB)")
    confirmacao = forms.CharField(required=False, widget=forms.HiddenInput)

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if arquivo.size > LIMITE_BYTES:
            raise forms.ValidationError("Arquivo excede 2 MiB.")
        return arquivo


@require_GET
def contratos(request):
    resposta = render(request, 'inventario/observacoes_contratos.html', {
        'perfis': PERFIS, 'versao_contrato': ObservacaoImportada.VERSAO})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_http_methods(["GET", "POST"])
def importar_web(request):
    form = ImportacaoForm(request.POST or None, request.FILES or None)
    previa = None
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        gravacao_iniciada = False
        try:
            conteudo = d["arquivo"].read(LIMITE_BYTES + 1)
            parametros = {k: d[k] for k in ("formato", "fonte", "versao", "observado_em", "confianca")}
            previa = preparar(conteudo=conteudo, usuario=request.user, **parametros)
            vinculo = {**parametros, "usuario": request.user.pk, "arquivo_sha256": previa["arquivo_sha256"]}
            if d["confirmacao"]:
                try:
                    validado = signing.loads(d["confirmacao"], salt="observacoes-previa-v1", max_age=600)
                except signing.BadSignature as erro:
                    raise ValidationError("Prévia inválida ou expirada; gere outra.") from erro
                if validado != vinculo:
                    raise ValidationError("Arquivo ou contexto mudou; gere outra prévia.")
                gravacao_iniciada = True
                r = importar(conteudo=conteudo, usuario=request.user, **parametros)
                messages.success(request, f"Importadas: {r['novos']}; já existentes: {r['repetidos']}; ignoradas: {r['ignorados']}.")
                return redirect("observacoes_lista")
            previa = {**previa, "total": len(previa["itens"]), "itens": previa["itens"][:20]}
            form = ImportacaoForm(initial={**parametros, "confirmacao": signing.dumps(vinculo, salt="observacoes-previa-v1")})
        except (ValidationError, IntegrityError) as erro:
            if not gravacao_iniciada:
                registrar_falha(d["formato"], request.user, etapa='previa')
            form.add_error(None, erro if isinstance(erro, ValidationError) else "Conflito na importação; nenhuma alteração foi salva.")
        except (DatabaseError, OSError):
            if not gravacao_iniciada:
                registrar_falha(d["formato"], request.user, etapa='previa')
            raise
    elif request.method == "POST" and request.FILES.get('arquivo'):
        registrar_falha(request.POST.get('formato', ''), request.user, etapa='formulario')
    resposta = render(request, "inventario/observacoes_importar.html", {"form": form, "previa": previa,
        "versao_contrato": ObservacaoImportada.VERSAO,
        "habilitado": settings.SAURON_IMPORTACAO_OBSERVACOES_ENABLED})
    resposta["Cache-Control"] = "no-store"
    return resposta


@require_GET
def lista(request):
    ultima = RevisaoObservacao.objects.filter(observacao_id=OuterRef("pk"), criada_em__gt=corte_retencao()).order_by("-pk")
    qs = visiveis().annotate(ultima_classificacao=Subquery(ultima.values("classificacao")[:1]))
    resposta = render(request, "inventario/observacoes_lista.html", paginar(qs, request))
    resposta["Cache-Control"] = "no-store"
    return resposta


@require_GET
def api_detalhe(request, pk):
    item = get_object_or_404(visiveis(), pk=pk)
    resposta = JsonResponse({"versao": item.versao_contrato, "origem": item.formato, "tipo": item.tipo,
        "identidade_fonte": item.identidade_fonte, "versao_fonte": item.versao_fonte,
        "identificador": item.identificador, "observado_em": item.observado_em.isoformat(),
        "recebido_em": item.recebido_em.isoformat(), "confianca": item.confianca,
        "erro": item.erro or None, "conteudo_sha256": item.conteudo_sha256, "dados": item.dados})
    resposta["Cache-Control"] = "no-store"
    return resposta


class RevisaoForm(forms.Form):
    classificacao = forms.ChoiceField(choices=RevisaoObservacao.CLASSIFICACOES)
    justificativa = forms.CharField(max_length=500, widget=forms.Textarea(attrs={"rows": 3}))
    revisar_em = forms.DateField(required=False, label="Revisar relação em", widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Obrigatório ao criar relação; entre amanhã e 90 dias.")


@require_http_methods(["GET", "POST"])
def detalhe(request, pk):
    observacao = get_object_or_404(visiveis(), pk=pk)
    form = RevisaoForm(request.POST or None)
    pode_revisar = request.user.has_perm("inventario.add_revisaoobservacao")
    if request.method == "POST":
        if not pode_revisar:
            raise PermissionDenied
        if form.is_valid():
            try:
                revisar(pk, form.cleaned_data["classificacao"], form.cleaned_data["justificativa"],
                        request.user, form.cleaned_data["revisar_em"])
            except (ValidationError, IntegrityError, ValueError) as erro:
                form.add_error(None, erro if isinstance(erro, ValidationError) else "Não foi possível registrar; confira dados e relações existentes.")
            else:
                messages.success(request, "Revisão registrada com auditoria.")
                return redirect("observacao_detalhe", pk=pk)
    from inventario.aplicacao.reconciliacao_ativo import PERMISSOES as PERMISSOES_RECONCILIACAO
    decisoes, servicos, decisoes_limitadas, servicos_limitados = None, None, False, False
    if request.user.has_perms(PERMISSOES_RECONCILIACAO) and observacao.formato == 'wazuh' and observacao.tipo == 'ALERTA':
        from inventario.aplicacao.cobertura import LEITURA as LEITURA_COBERTURA
        from inventario.models import MembroPerimetro
        visiveis_decisoes = ReconciliacaoObservacao.objects.filter(observacao=observacao, criada_em__gt=corte_retencao())
        ultima = visiveis_decisoes.filter(ativo_id=OuterRef('ativo_id')).order_by('-criada_em', '-pk')
        decisoes = list(visiveis_decisoes.filter(pk=Subquery(ultima.values('pk')[:1]))
                        .select_related('ativo', 'autor').order_by('-criada_em', '-pk')[:21])
        decisoes, decisoes_limitadas = decisoes[:20], len(decisoes) > 20
        if request.user.has_perms((*LEITURA_COBERTURA, 'inventario.view_serviconegocio')):
            ativos_confirmados = [item.ativo_id for item in decisoes if item.resultado == 'CONFIRMADA']
            membros = MembroPerimetro.objects.filter(ativo_id__in=ativos_confirmados,
                perimetro__servicos_negocio__isnull=False).values('ativo_id', 'perimetro__servicos_negocio__id',
                'perimetro__servicos_negocio__nome').order_by('perimetro__servicos_negocio__nome', 'perimetro__servicos_negocio__id', 'ativo_id')
            servicos = list(membros[:51])
            servicos, servicos_limitados = servicos[:50], len(servicos) > 50
    resposta = render(request, "inventario/observacoes_detalhe.html", {"observacao": observacao, "form": form,
        "pode_revisar": pode_revisar, "pode_reconciliar": observacao.formato == 'wazuh' and observacao.tipo == 'ALERTA' and request.user.has_perms(PERMISSOES_RECONCILIACAO),
        "decisoes_ativos": decisoes, "decisoes_limitadas": decisoes_limitadas,
        "observacao_multiplos_ativos": bool(decisoes and sum(item.resultado == 'CONFIRMADA' for item in decisoes) > 1),
        "servicos_associados": servicos, "servicos_limitados": servicos_limitados,
        "revisoes": observacao.revisoes.filter(criada_em__gt=corte_retencao()).select_related("autor", "relacao")[:100]})
    resposta["Cache-Control"] = "no-store"
    return resposta


class ReconciliacaoForm(forms.Form):
    ativo_id = forms.CharField(max_length=60, label='Código do ativo')
    resultado = forms.ChoiceField(choices=ReconciliacaoObservacao.RESULTADOS, label='Decisão')
    justificativa = forms.CharField(max_length=500, label='Evidência e justificativa', widget=forms.Textarea(attrs={'rows': 3}))


@require_http_methods(['GET', 'POST'])
def reconciliar(request, pk):
    from inventario.aplicacao.reconciliacao_ativo import candidatos, registrar
    observacao = get_object_or_404(visiveis(), pk=pk)
    form = ReconciliacaoForm(request.POST or None)
    anteriores, erro = [], None
    try:
        anteriores = list(candidatos(observacao, request.user)[:21])
    except ValidationError as exc:
        erro = '; '.join(exc.messages)
    ultimas = {}
    for item in anteriores[:20]:
        ultimas.setdefault((item.observacao_id, item.ativo_id), item)
    ativos_confirmados = {item.ativo_id for item in ultimas.values() if item.resultado == 'CONFIRMADA'}
    if request.method == 'POST' and not erro and form.is_valid():
        try:
            registrar(pk, form.cleaned_data['ativo_id'], form.cleaned_data['resultado'],
                      form.cleaned_data['justificativa'], request.user)
        except Ativo.DoesNotExist:
            form.add_error('ativo_id', 'Ativo não encontrado.')
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, 'Decisão registrada. O inventário e as incidências não foram alterados.')
            return redirect('reconciliar_observacao', pk=pk)
    resposta = render(request, 'inventario/reconciliacao_observacao.html', {'observacao': observacao, 'form': form,
        'erro': erro, 'anteriores': anteriores[:20], 'limitado': len(anteriores) > 20,
        'confirmacoes_ativos_distintos': len(ativos_confirmados) > 1})
    resposta['Cache-Control'] = 'no-store'
    return resposta


class RetencaoForm(forms.Form):
    dias = forms.IntegerField(label="Prazo em dias", min_value=30, max_value=180, initial=90)


@require_http_methods(["GET", "POST"])
def retencao(request):
    politica = PoliticaRetencaoObservacoes.objects.filter(pk=1).select_related("atualizado_por").first()
    dias = politica.dias if politica else 90
    form = RetencaoForm(request.POST or None, initial={"dias": dias})
    if request.method == "POST" and form.is_valid():
        try:
            alterar_retencao(form.cleaned_data["dias"], request.user)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, "Prazo salvo; a próxima rotina processará os registros vencidos.")
            return redirect("observacoes_retencao")
    corte = corte_retencao()
    pendencias = {"observacoes": ObservacaoImportada.objects.filter(recebido_em__lte=corte).exclude(erro="RETENCAO_EXPIRADA").count(),
                  "revisoes": RevisaoObservacao.objects.filter(criada_em__lte=corte).count()}
    resposta = render(request, "inventario/observacoes_retencao.html", {"form": form, "politica": politica,
        "dias": dias, "pendencias": pendencias})
    resposta["Cache-Control"] = "no-store"
    return resposta
