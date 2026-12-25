from django import forms
import hashlib
import re
from django.contrib import messages
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError
from django.db.models import Max, Subquery
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from inventario.aplicacao.scanner import LIMITE, extrair_relatorio, gravar, registrar_falha, revisar
from inventario.aplicacao.comparacao_scanner import comparar_relatorios
from inventario.aplicacao.cobertura import LEITURA as LEITURA_COBERTURA
from inventario.dominio.contrato_scanner import PERFIS_SCANNER
from inventario.models import AchadoComponente, Ativo, DecisaoAchadoScanner, Incidencia, RelatorioScanner, RevisaoAchadoScanner, RevisaoAliasScanner, ServicoNegocio
from inventario.web.paginacao import paginar
from inventario.web.contexto_navegacao import ativo_sugerido


class ScannerForm(forms.Form):
    ativo = forms.ModelChoiceField(queryset=Ativo.objects.all())
    escopo = forms.CharField(max_length=200, label="Escopo examinado")
    origem = forms.CharField(max_length=200, label="Origem do relatório")
    formato = forms.ChoiceField(choices=[(perfil.codigo, f'{perfil.nome} JSON') for perfil in PERFIS_SCANNER], required=False, initial='trivy')
    observado_em = forms.CharField(required=False, max_length=40, label='Data observada (OSV ou Grype)',
        help_text='Para OSV e Grype, declare a data da varredura com fuso, por exemplo 2026-11-18T10:30:00-03:00. Para Trivy, usa-se a data do arquivo.')
    arquivo = forms.FileField(label="Relatório JSON (até 2 MB)")
    confirmacao = forms.CharField(required=False, widget=forms.HiddenInput)

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if arquivo.size > LIMITE:
            raise forms.ValidationError("Arquivo excede 2 MB.")
        return arquivo


class CompararScannerForm(forms.Form):
    anterior = forms.ModelChoiceField(queryset=RelatorioScanner.objects.select_related("ativo"), label="Relatório anterior")
    atual = forms.ModelChoiceField(queryset=RelatorioScanner.objects.select_related("ativo"), label="Relatório atual")


@require_GET
def comparacao(request):
    form = CompararScannerForm(request.GET or None)
    resultado = None
    servicos = None
    servicos_limitados = False
    if form.is_valid():
        try:
            resultado = comparar_relatorios(form.cleaned_data["anterior"], form.cleaned_data["atual"])
            if request.user.has_perms((*LEITURA_COBERTURA, "inventario.view_serviconegocio")):
                encontrados = list(ServicoNegocio.objects.filter(
                    perimetro__membros__ativo_id=form.cleaned_data["anterior"].ativo_id
                ).select_related("perimetro")[:51])
                servicos, servicos_limitados = encontrados[:50], len(encontrados) > 50
        except ValidationError as erro:
            form.add_error(None, erro)
    resposta = render(request, "inventario/scanner_comparar.html", {"form": form, "resultado": resultado,
        "servicos": servicos, "servicos_limitados": servicos_limitados})
    resposta["Cache-Control"] = "no-store"
    return resposta


@require_http_methods(["GET", "POST"])
def importar(request):
    inicial = {}
    ativo, contexto_invalido = ativo_sugerido(request)
    if ativo:
        inicial['ativo'] = ativo
    formato_invalido = False
    if request.method == 'GET' and 'formato' in request.GET:
        formatos = request.GET.getlist('formato')
        if len(formatos) == 1 and formatos[0] in {perfil.codigo for perfil in PERFIS_SCANNER}:
            inicial['formato'] = formatos[0]
        else:
            formato_invalido = True
    form = ScannerForm(request.POST or None, request.FILES or None, initial=inicial)
    previa = None
    if request.method == "POST" and form.is_valid():
        dados = form.cleaned_data
        gravacao_iniciada = False
        try:
            conteudo = dados["arquivo"].read(LIMITE + 1)
            formato = dados['formato'] or 'trivy'
            data, achados, ignorados, assinatura = extrair_relatorio(conteudo, formato, dados['observado_em'])
            vinculo = {"usuario": request.user.pk, "ativo": dados["ativo"].pk, "escopo": dados["escopo"],
                       "origem": dados["origem"], "sha256": assinatura, "arquivo_sha256": hashlib.sha256(conteudo).hexdigest(), "formato": formato, "observado_em": dados['observado_em']}
            if dados["confirmacao"]:
                try:
                    validado = signing.loads(dados["confirmacao"], salt="scanner-previa", max_age=600)
                except signing.BadSignature as erro:
                    raise ValidationError("Prévia inválida ou expirada; gere outra.") from erro
                if validado != vinculo:
                    raise ValidationError("O relatório ou seu contexto mudou; gere outra prévia.")
                gravacao_iniciada = True
                relatorio, novo = gravar(dados["ativo"].pk, dados["escopo"], dados["origem"], conteudo, request.user,
                                         formato=formato, observado_em=dados['observado_em'])
                messages.success(request, "Relatório registrado para revisão." if novo else "Relatório já importado.")
                return redirect("scanner_detalhe", pk=relatorio.pk)
            previa = {"data": data, "achados": achados, "ignorados": ignorados, "formato": formato,
                      "data_futura": data > timezone.now()}
            if formato == 'grype':
                from inventario.aplicacao.scanner_grype import extrair_avisos_grype
                avisos = extrair_avisos_grype(conteudo)
                previa.update(avisos_ghsa=avisos[:50], total_avisos_ghsa=len(avisos))
            elif formato == 'osv':
                from inventario.aplicacao.scanner_osv import extrair_avisos_osv
                avisos = extrair_avisos_osv(conteudo)
                previa.update(avisos_ghsa=avisos[:50], total_avisos_ghsa=len(avisos))
            elif formato == 'trivy':
                from inventario.dominio.identificadores_scanner import extrair_avisos_trivy
                avisos = extrair_avisos_trivy(conteudo)
                previa.update(avisos_ghsa=avisos[:50], total_avisos_ghsa=len(avisos))
            form = ScannerForm(initial={"ativo": dados["ativo"], "escopo": dados["escopo"], "origem": dados["origem"],
                                        "formato": formato, "observado_em": dados['observado_em'],
                                        "confirmacao": signing.dumps(vinculo, salt="scanner-previa")})
        except ValidationError as erro:
            if not gravacao_iniciada:
                registrar_falha(dados['formato'] or 'trivy', 'previa', request.user)
            form.add_error(None, erro)
        except (DatabaseError, OSError):
            if not gravacao_iniciada:
                registrar_falha(dados['formato'] or 'trivy', 'previa', request.user)
            raise
    elif request.method == "POST" and request.FILES.get('arquivo'):
        registrar_falha(request.POST.get('formato', ''), 'formulario', request.user)
    return render(request, "inventario/scanner.html", {"form": form, "previa": previa, "contexto_invalido": contexto_invalido,
        "formato_invalido": formato_invalido,
        "relatorios": RelatorioScanner.objects.select_related("ativo").all()[:50]})


@require_GET
def detalhe(request, pk):
    relatorio = get_object_or_404(RelatorioScanner.objects.select_related("ativo", "importado_por"), pk=pk)
    ultimas = relatorio.revisoes.order_by().values("indice").annotate(ultimo=Max("pk")).values("ultimo")
    revisoes = dict(RevisaoAchadoScanner.objects.filter(pk__in=Subquery(ultimas)).values_list("indice", "classificacao"))
    escolhas = [("TODOS", "Todos"), ("PENDENTE", "Sem revisão"), *RevisaoAchadoScanner.CLASSIFICACOES]
    filtro = request.GET.get("estado", "TODOS")
    if filtro not in dict(escolhas):
        filtro = "TODOS"
    linhas = [{**item, "indice": indice, "estado": revisoes.get(indice, "PENDENTE")}
              for indice, item in enumerate(relatorio.achados)]
    for item in linhas:
        item["estado_rotulo"] = dict(escolhas).get(item["estado"], "Desconhecido")
    resumo = {chave: sum(item["estado"] == chave for item in linhas) for chave, _ in escolhas if chave != "TODOS"}
    if filtro != "TODOS":
        linhas = [item for item in linhas if item["estado"] == filtro]
    navegacao = paginar(linhas, request)
    from inventario.aplicacao.contexto_achado_scanner import associar_candidatos
    associar_candidatos(request.user, relatorio, navegacao['pagina'].object_list)
    arquivos = list(relatorio.arquivos_origem.select_related('recebido_por')[:21])
    servicos, servicos_limitados = None, False
    if request.user.has_perms((*LEITURA_COBERTURA, 'inventario.view_serviconegocio')):
        encontrados = list(ServicoNegocio.objects.filter(
            perimetro__membros__ativo_id=relatorio.ativo_id).order_by('nome', 'pk')[:21])
        servicos, servicos_limitados = encontrados[:20], len(encontrados) > 20
    resposta = render(request, "inventario/scanner_detalhe.html", {"relatorio": relatorio, "escolhas": escolhas,
        "estado": filtro, "resumo": resumo, "arquivos": arquivos[:20], "arquivos_limitados": len(arquivos) > 20,
        'servicos_associados': servicos, 'servicos_limitados': servicos_limitados,
        **navegacao})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_GET
def arquivos(request, pk):
    relatorio = get_object_or_404(RelatorioScanner.objects.select_related('ativo'), pk=pk)
    navegacao = paginar(relatorio.arquivos_origem.select_related('recebido_por'), request)
    from inventario.aplicacao.documentos import ESCRITA as ESCRITA_DOCUMENTOS
    valor = request.GET.get('achado', '')
    indice = int(valor) if len(valor) <= 8 and valor.isascii() and valor.isdigit() else None
    if (not request.user.has_perms(ESCRITA_DOCUMENTOS) or not isinstance(relatorio.achados, list)
            or indice is None or indice >= len(relatorio.achados)):
        indice = None
    resposta = render(request, 'inventario/scanner_arquivos.html',
                      {'relatorio': relatorio, 'indice_revisao': indice, **navegacao})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_GET
def avisos_arquivo(request, pk, arquivo_pk):
    from inventario.aplicacao.documentos import ESCRITA
    from inventario.aplicacao.scanner_grype import VERSAO_PURL_GRYPE
    from inventario.aplicacao.scanner_osv import VERSAO_PURL_OSV
    from inventario.dominio.identificadores_scanner import VERSAO
    from inventario.models import ArquivoRelatorioScanner, IdentificadoresArquivoScanner

    relatorio = get_object_or_404(RelatorioScanner.objects.select_related('ativo'), pk=pk, formato__in=('grype', 'osv', 'trivy'))
    arquivo = get_object_or_404(ArquivoRelatorioScanner, pk=arquivo_pk, relatorio=relatorio)
    versao = {'grype': VERSAO_PURL_GRYPE, 'osv': VERSAO_PURL_OSV, 'trivy': VERSAO}[relatorio.formato]
    anteriores = {'osv': 'sauron.osv-purl/4', 'grype': 'sauron.grype-purl/2'}
    versoes = [versao, anteriores[relatorio.formato]] if relatorio.formato in anteriores else [versao]
    metadados = IdentificadoresArquivoScanner.objects.filter(arquivo=arquivo, versao__in=versoes).first()
    avisos = metadados.dados.get('avisos_ghsa') if metadados and isinstance(metadados.dados, dict) else None
    if relatorio.formato == 'trivy' and (not metadados or not isinstance(metadados.dados, dict)
                                        or metadados.dados.get('versao_avisos') != 'sauron.trivy-ghsa/1'):
        avisos = None
    if not isinstance(avisos, list):
        avisos = None
    resposta = render(request, 'inventario/scanner_avisos.html', {
        'relatorio': relatorio, 'arquivo': arquivo, 'disponivel': avisos is not None,
        'pode_indexar': request.user.has_perms(ESCRITA),
        **paginar(avisos or [], request),
    })
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_GET
def aliases(request):
    from inventario.models import AliasScanner
    registros = AliasScanner.objects.select_related('arquivo__relatorio__ativo').order_by('ghsa', 'pk')
    identificador = request.GET.get('identificador', '').strip().upper()
    if identificador:
        registros = registros.filter(ghsa=identificador) if len(identificador) <= 30 else registros.none()
    resposta = render(request, 'inventario/scanner_aliases.html', {**paginar(registros, request),
                       'identificador': identificador})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_POST
def indexar_aliases(request, pk, arquivo_pk):
    from inventario.aplicacao.aliases_scanner import indexar_arquivo
    from inventario.models import ArquivoRelatorioScanner
    arquivo = get_object_or_404(ArquivoRelatorioScanner, pk=arquivo_pk, relatorio_id=pk, relatorio__formato__in=('osv', 'grype', 'trivy'))
    try:
        novos = indexar_arquivo(arquivo.pk, request.user)
        messages.success(request, f'{novos} pares adicionados ao índice.')
    except ValidationError as exc:
        messages.error(request, '; '.join(exc.messages))
    return redirect('scanner_avisos_arquivo', pk=pk, arquivo_pk=arquivo_pk)


class RevisaoAliasScannerForm(forms.Form):
    classificacao = forms.ChoiceField(choices=RevisaoAliasScanner.CLASSIFICACOES, label='Avaliação desta declaração')
    justificativa = forms.CharField(max_length=500, label='Fundamentação da revisão', widget=forms.Textarea)
    confirmacao = forms.CharField(widget=forms.HiddenInput)


@require_http_methods(['GET', 'POST'])
def revisao_alias_scanner(request, pk):
    import uuid
    from inventario.aplicacao.aliases_scanner import contexto_alias, revisar_alias
    from inventario.aplicacao.documentos import ESCRITA
    from inventario.models import AliasScanner
    alias = get_object_or_404(AliasScanner.objects.select_related('arquivo__relatorio__ativo'), pk=pk)
    pode = request.user.has_perms(ESCRITA)
    if request.method == 'POST' and not pode:
        raise PermissionDenied
    contexto, erro = None, None
    try:
        contexto = contexto_alias(alias)
    except ValidationError as exc:
        erro = '; '.join(exc.messages)
    inicial = {}
    if contexto and pode:
        inicial['confirmacao'] = signing.dumps({'usuario': request.user.pk, 'alias': alias.pk,
            'contexto': contexto, 'nonce': str(uuid.uuid4())}, salt='revisao-alias-scanner-v1')
    form = RevisaoAliasScannerForm(request.POST or None, initial=inicial)
    if request.method == 'POST' and contexto and form.is_valid():
        try:
            token = signing.loads(form.cleaned_data['confirmacao'], salt='revisao-alias-scanner-v1', max_age=600)
            if (not isinstance(token, dict) or set(token) != {'usuario', 'alias', 'contexto', 'nonce'}
                    or token['usuario'] != request.user.pk or token['alias'] != alias.pk):
                raise ValidationError('Confirmação inválida; abra novamente a revisão.')
            _, nova = revisar_alias(alias.pk, form.cleaned_data['classificacao'], form.cleaned_data['justificativa'],
                                    token['contexto'], token['nonce'], request.user)
            messages.success(request, 'Revisão registrada.' if nova else 'Esta revisão já havia sido registrada.')
            return redirect('revisao_alias_scanner', pk=alias.pk)
        except signing.BadSignature:
            form.add_error(None, 'Confirmação inválida ou expirada; abra novamente a revisão.')
        except ValidationError as exc:
            form.add_error(None, exc)
    revisoes = alias.revisoes.select_related('autor').order_by('-criada_em', '-pk')
    resposta = render(request, 'inventario/revisao_alias_scanner.html', {**paginar(revisoes, request),
        'alias': alias, 'contexto': contexto, 'erro': erro, 'pode_revisar': pode, 'form': form})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_GET
def historico(request, pk, indice):
    from django.http import Http404
    from inventario.aplicacao.documentos import ESCRITA as ESCRITA_DOCUMENTOS
    from inventario.aplicacao.historico_scanner import historico_achado
    relatorio = get_object_or_404(RelatorioScanner.objects.select_related('ativo', 'importado_por'), pk=pk)
    if indice < 0 or indice >= len(relatorio.achados):
        raise Http404
    resultado = historico_achado(relatorio, indice, ver_revisoes=request.user.has_perms(ESCRITA_DOCUMENTOS))
    resposta = render(request, 'inventario/scanner_historico.html', {'referencia': relatorio, **resultado})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_GET
def fontes_componente(request, pk, indice, componente_id):
    from django.http import Http404
    relatorio = get_object_or_404(RelatorioScanner.objects.select_related('ativo'), pk=pk)
    if not isinstance(relatorio.achados, list) or not 0 <= indice < len(relatorio.achados):
        raise Http404
    item = relatorio.achados[indice]
    cve = item.get('cve') if isinstance(item, dict) else None
    if not isinstance(cve, str) or not re.fullmatch(r'CVE-[0-9]{4}-[0-9]{4,21}', cve):
        raise Http404
    componente = get_object_or_404(AchadoComponente.objects.select_related('software', 'incidencia'),
        pk=componente_id, incidencia__ativo_id=relatorio.ativo_id,
        incidencia__vulnerabilidade__cve_id__iexact=cve, software__ativo_id=relatorio.ativo_id, cve_id__iexact=cve)
    fontes = componente.fontes.filter(ativo_id=relatorio.ativo_id).only(
        'id', 'tipo', 'origem', 'escopo', 'sha256', 'importado_em').order_by('-importado_em', '-pk')
    arquivo = request.GET.get('arquivo', '').strip().lower()
    if not re.fullmatch(r'[0-9a-f]{64}', arquivo) or not relatorio.arquivos_origem.filter(sha256_arquivo=arquivo).exists():
        arquivo = ''
    resposta = render(request, 'inventario/scanner_fontes_componente.html',
        {'relatorio': relatorio, 'indice': indice, 'componente': componente, 'arquivo': arquivo,
         **paginar(fontes, request)})
    resposta['Cache-Control'] = 'no-store'
    return resposta


class RevisaoForm(forms.Form):
    classificacao = forms.ChoiceField(choices=RevisaoAchadoScanner.CLASSIFICACOES)
    justificativa = forms.CharField(max_length=500, label="Justificativa", widget=forms.Textarea(attrs={"rows": 3}))


class DecisaoForm(forms.Form):
    revisao_id = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    contexto_identidade = forms.CharField(max_length=16384, widget=forms.HiddenInput)
    arquivo_sha256 = forms.CharField(max_length=64, required=False, label='SHA-256 do arquivo revisado',
        help_text='Obrigatório quando há arquivos registrados; copie da procedência do relatório.')
    incidencia_id = forms.ChoiceField(required=False, label='Incidência existente')
    criar_sugestao = forms.BooleanField(required=False, label='Criar incidência sugerida se necessário')
    decisao = forms.ChoiceField(choices=DecisaoAchadoScanner.DECISOES, label='Decisão de triagem')
    justificativa = forms.CharField(max_length=500, label='Justificativa da decisão', widget=forms.Textarea(attrs={'rows': 3}))
    confirmar = forms.BooleanField(label='Revisei a evidência e entendo que esta decisão não altera o estado da incidência.')

    def __init__(self, *args, incidencias, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['incidencia_id'].choices = [('', 'Selecione ou crie uma sugestão')] + [
            (i.pk, f'{i.pk} · {i.get_status_display()}') for i in incidencias]


@require_http_methods(["GET", "POST"])
def revisao(request, pk, indice):
    relatorio = get_object_or_404(RelatorioScanner, pk=pk)
    if indice >= len(relatorio.achados):
        from django.http import Http404
        raise Http404
    achado = relatorio.achados[indice]
    incidencias = list(Incidencia.objects.filter(ativo_id=relatorio.ativo_id,
        vulnerabilidade__cve_id__iexact=achado["cve"]).select_related('software', 'vulnerabilidade').order_by("pk")[:21])
    incidencias, incidencias_limitadas = incidencias[:20], len(incidencias) > 20
    revisoes = relatorio.revisoes.filter(indice=indice).select_related('autor').order_by('-pk')
    ultima = revisoes.first()
    arquivos = list(relatorio.arquivos_origem.all()[:2])
    acao = request.POST.get('acao', 'revisar')
    hash_padrao = arquivos[0].sha256_arquivo if len(arquivos) == 1 else ''
    hash_explorado = (request.POST.get('arquivo_sha256', '') if request.method == 'POST' and acao == 'decidir'
                      else request.GET.get('arquivo', hash_padrao)).strip()[:65].lower()
    if request.method == 'POST' and acao == 'decidir':
        incidencia_id = request.POST.get('incidencia_id', '')
    else:
        incidencia_id = request.GET.get('incidencia', incidencias[0].pk if len(incidencias) == 1 else '')
    incidencia_explorada = next((i for i in incidencias if i.pk == incidencia_id), None)
    from inventario.aplicacao.identidade_scanner import assinar_contexto, consultar
    identidade = consultar(request.user, relatorio, indice, hash_explorado, incidencia_explorada)
    contexto_identidade = assinar_contexto(request.user, relatorio, indice, ultima.pk if ultima else None,
                                          hash_explorado, incidencia_explorada, identidade)
    form = RevisaoForm(request.POST if request.method == 'POST' and acao == 'revisar' else None)
    decisao_form = DecisaoForm(request.POST if request.method == 'POST' and acao == 'decidir' else None,
                               incidencias=incidencias, initial={'revisao_id': ultima.pk if ultima else None,
                                   'arquivo_sha256': hash_explorado, 'incidencia_id': incidencia_explorada.pk if incidencia_explorada else '',
                                   'contexto_identidade': contexto_identidade})
    if request.method == 'POST' and acao == 'revisar' and form.is_valid():
        revisar(pk, indice, form.cleaned_data['classificacao'], form.cleaned_data['justificativa'], request.user)
        messages.success(request, 'Revisão registrada. Nenhuma incidência foi alterada.')
        return redirect('scanner_revisao', pk=pk, indice=indice)
    if request.method == 'POST' and acao == 'decidir' and decisao_form.is_valid():
        from inventario.aplicacao.decisao_achado_scanner import decidir
        dados = decisao_form.cleaned_data
        if not relatorio.revisoes.filter(pk=dados['revisao_id'], indice=indice).exists():
            decisao_form.add_error(None, 'Revisão inválida para este achado.')
        else:
            try:
                registro = decidir(request.user, dados['revisao_id'], dados['incidencia_id'],
                                   dados['criar_sugestao'], dados['decisao'], dados['justificativa'], dados['arquivo_sha256'],
                                   contexto_identidade=dados['contexto_identidade'])
            except (ValidationError, Incidencia.DoesNotExist, Ativo.DoesNotExist) as erro:
                decisao_form.add_error(None, erro if isinstance(erro, ValidationError) else 'Ativo ou incidência não encontrado.')
            else:
                messages.success(request, f'Decisão vinculada à incidência {registro.incidencia_id}; revise seu tratamento separadamente.')
                return redirect('scanner_revisao', pk=pk, indice=indice)
    if decisao_form.is_bound:
        dados_renderizados = decisao_form.data.copy()
        dados_renderizados['contexto_identidade'] = contexto_identidade
        decisao_form.data = dados_renderizados
    decisoes = DecisaoAchadoScanner.objects.filter(revisao__relatorio=relatorio, revisao__indice=indice).select_related('autor', 'incidencia', 'revisao', 'arquivo')[:21]
    decisoes = list(decisoes)
    resposta = render(request, "inventario/scanner_revisao.html", {"form": form, "relatorio": relatorio,
        "indice": indice, "achado": achado, "incidencias": incidencias,
        "incidencias_limitadas": incidencias_limitadas, 'ultima_revisao': ultima, 'decisao_form': decisao_form,
        'decisoes': decisoes[:20], 'decisoes_limitadas': len(decisoes) > 20, 'revisoes': revisoes[:100],
        'identidade': identidade, 'hash_explorado': hash_explorado, 'incidencia_explorada': incidencia_explorada})
    resposta["Cache-Control"] = "no-store"
    return resposta
