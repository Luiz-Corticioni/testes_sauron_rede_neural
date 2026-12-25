"""Interface de documentos: leitura paginada; escrita autorizada e sem rede."""
from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.core import signing
from django.db.models import Prefetch
from django.http import HttpResponse
import hashlib
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_GET
from inventario.aplicacao.documentos import importar, indexar_documento, reconciliar, ESCRITA
from inventario.dominio.documentos import MAX_BYTES, carregar
from inventario.models import Ativo, AvisoSBOM, DocumentoInventario, RevisaoAliasSBOM
from inventario.web.paginacao import paginar


class ImportacaoDocumento(forms.Form):
    ativo = forms.ModelChoiceField(queryset=Ativo.objects.all())
    arquivo = forms.FileField(label="CycloneDX ou OpenVEX JSON, até 2 MB")
    escopo = forms.CharField(max_length=200, label="Aplicação/implantação descrita")
    origem = forms.CharField(max_length=200, label="Origem declarada (ferramenta ou fornecedor)")
    aplicar = forms.BooleanField(required=False, label="Gravar após validar (desmarcado: apenas prévia)")
    confirmacao = forms.CharField(required=False, widget=forms.HiddenInput)

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if arquivo.size > MAX_BYTES:
            raise forms.ValidationError("Arquivo excede 2 MB.")
        return arquivo


@require_http_methods(["GET", "POST"])
def lista(request):
    pode = request.user.has_perms(ESCRITA)
    if request.method == "POST" and not pode:
        raise PermissionDenied
    form = ImportacaoDocumento(request.POST if request.method == "POST" else None, request.FILES or None,
                              initial={"ativo": request.GET.get("ativo")})
    resultado = None
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            conteudo = d["arquivo"].read(MAX_BYTES+1)
            vinculo = {"usuario": request.user.pk, "ativo": d["ativo"].pk, "escopo": d["escopo"],
                       "origem": d["origem"], "arquivo_sha256": hashlib.sha256(conteudo).hexdigest()}
            if d["aplicar"]:
                try:
                    validado = signing.loads(d["confirmacao"], salt="documento-previa-v1", max_age=600)
                except signing.BadSignature as erro:
                    raise ValidationError("Prévia ausente, inválida ou expirada; gere outra.") from erro
                if validado != vinculo:
                    raise ValidationError("Arquivo ou contexto mudou; gere outra prévia.")
            resultado = importar(d["ativo"].pk, conteudo, request.user, d["escopo"], d["origem"], d["aplicar"])
            if not d["aplicar"]:
                form = ImportacaoDocumento(initial={"ativo": d["ativo"], "escopo": d["escopo"],
                    "origem": d["origem"], "confirmacao": signing.dumps(vinculo, salt="documento-previa-v1")})
        except (ValueError, ValidationError) as erro:
            form.add_error(None, erro)
    docs = DocumentoInventario.objects.select_related("ativo", "importado_por").defer("conteudo")
    if request.GET.get("ativo"):
        docs = docs.filter(ativo_id=request.GET["ativo"])
    resposta = render(request, "inventario/documentos.html", {**paginar(docs, request), "form": form, "resultado": resultado, "pode_importar": pode})
    resposta["Cache-Control"] = "no-store"
    return resposta


@require_http_methods(["GET", "POST"])
def detalhe(request, pk):
    doc = get_object_or_404(DocumentoInventario.objects.select_related("ativo", "importado_por").defer("conteudo"), pk=pk)
    resultado = None
    erro = None
    pode = request.user.has_perms(ESCRITA)
    if request.method == "POST":
        if not pode:
            raise PermissionDenied
        try:
            if request.POST.get('acao') == 'indexar_avisos' and doc.tipo == 'SBOM':
                resultado = {'indexados': indexar_documento(doc.pk, request.user)}
            elif not request.POST.get('acao'):
                resultado = {"vinculados": reconciliar(doc, request.user)}
            else:
                raise ValidationError('Ação inválida para o documento.')
        except (ValueError, ValidationError) as exc:
            erro = str(exc)
    componentes = paginar(doc.componentes.select_related("software").order_by("pk"), request)
    avisos, avisos_erro = [], ""
    if doc.tipo == "SBOM":
        conteudo = doc.conteudo.encode("utf-8")
        if hashlib.sha256(conteudo).hexdigest() != doc.sha256:
            avisos_erro = "Integridade do documento divergente; avisos indisponíveis."
        else:
            try:
                avisos = carregar(conteudo)[2].get("avisos", [])
            except ValueError:
                avisos_erro = "Não foi possível interpretar os avisos do documento arquivado."
    return render(request, "inventario/documento.html", {**componentes, "doc": doc, "pode_importar": pode,
        "avisos_externos": avisos, "avisos_erro": avisos_erro,
        "declaracoes": doc.declaracoes.order_by("pk"), "achados": doc.achados.select_related("software", "incidencia").prefetch_related(Prefetch("fontes",
            queryset=DocumentoInventario.objects.only("id", "origem", "escopo", "importado_em").order_by("-importado_em", "-pk")[:5], to_attr="fontes_resumo")), "resultado": resultado, "erro": erro})


@require_GET
def avisos(request):
    registros = AvisoSBOM.objects.select_related('item__software__ativo', 'item__documento').order_by('identificador', 'pk')
    software = request.GET.get('software', '')
    identificador = request.GET.get('identificador', '').strip().upper()
    if software:
        if (not software.isascii() or not software.isdigit() or len(software) > 19
                or not 1 <= int(software) <= 2**63 - 1):
            registros = registros.none()
        else:
            registros = registros.filter(item__software_id=int(software))
    if identificador:
        registros = registros.filter(identificador=identificador) if len(identificador) <= 30 else registros.none()
    resposta = render(request, 'inventario/avisos_sbom.html', {**paginar(registros, request),
        'software_filtro': software, 'identificador_filtro': identificador})
    resposta['Cache-Control'] = 'no-store'
    return resposta


class RevisaoAliasForm(forms.Form):
    cve = forms.ChoiceField(label='Referência CVE declarada')
    classificacao = forms.ChoiceField(choices=RevisaoAliasSBOM.CLASSIFICACOES, label='Avaliação desta referência')
    justificativa = forms.CharField(max_length=500, label='Fundamentação da revisão', widget=forms.Textarea)
    confirmacao = forms.CharField(widget=forms.HiddenInput)

    def __init__(self, *args, candidatos=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cve'].choices = [(codigo, codigo) for codigo in candidatos]


@require_http_methods(['GET', 'POST'])
def revisao_alias(request, pk):
    import uuid
    from django.contrib import messages
    from inventario.aplicacao.aliases_sbom import contexto_aviso, revisar_alias

    aviso = get_object_or_404(AvisoSBOM.objects.select_related('item__software', 'item__documento'), pk=pk,
                              identificador__startswith='GHSA-')
    pode = request.user.has_perms(ESCRITA)
    if request.method == 'POST' and not pode:
        raise PermissionDenied
    contexto, erro = None, None
    try:
        contexto = contexto_aviso(aviso)
    except ValidationError as exc:
        erro = '; '.join(exc.messages)
    inicial = {}
    if contexto and pode:
        inicial['confirmacao'] = signing.dumps({'usuario': request.user.pk, 'aviso': aviso.pk,
            'contexto': contexto, 'nonce': str(uuid.uuid4())}, salt='revisao-alias-sbom-v1')
    form = RevisaoAliasForm(request.POST or None, candidatos=aviso.cves_referenciadas if contexto else (), initial=inicial)
    if request.method == 'POST' and contexto and form.is_valid():
        try:
            token = signing.loads(form.cleaned_data['confirmacao'], salt='revisao-alias-sbom-v1', max_age=600)
            if (not isinstance(token, dict) or set(token) != {'usuario', 'aviso', 'contexto', 'nonce'}
                    or token['usuario'] != request.user.pk or token['aviso'] != aviso.pk):
                raise ValidationError('Confirmação inválida; abra novamente a revisão.')
            _, nova = revisar_alias(aviso.pk, form.cleaned_data['cve'], form.cleaned_data['classificacao'],
                                    form.cleaned_data['justificativa'], token['contexto'], token['nonce'], request.user)
            messages.success(request, 'Revisão registrada.' if nova else 'Esta revisão já havia sido registrada.')
            return redirect('revisao_alias_sbom', pk=aviso.pk)
        except signing.BadSignature:
            form.add_error(None, 'Confirmação inválida ou expirada; abra novamente a revisão.')
        except ValidationError as exc:
            form.add_error(None, exc)
    revisoes = aviso.revisoes_alias.select_related('autor').order_by('-criada_em', '-pk')
    resposta = render(request, 'inventario/revisao_alias_sbom.html', {**paginar(revisoes, request),
        'aviso': aviso, 'contexto': contexto, 'erro': erro, 'pode_revisar': pode, 'form': form})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_GET
def baixar(request, pk):
    doc = get_object_or_404(DocumentoInventario, pk=pk)
    canonico = doc.conteudo
    if hashlib.sha256(canonico.encode()).hexdigest() != doc.sha256:
        return HttpResponse("Integridade do documento divergente; consulte a auditoria.", status=409)
    resposta = HttpResponse(canonico, content_type="application/json")
    resposta["Content-Disposition"] = f'attachment; filename="documento-{doc.pk}.json"'
    return resposta
