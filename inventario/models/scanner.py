from django.conf import settings
from django.db import models


class RelatorioScanner(models.Model):
    ativo = models.ForeignKey("Ativo", on_delete=models.PROTECT)
    escopo = models.CharField(max_length=200)
    origem = models.CharField(max_length=200)
    observado_em = models.DateTimeField()
    sha256 = models.CharField(max_length=64)
    formato = models.CharField(max_length=20, default="legado")
    alvo_sha256 = models.CharField(max_length=64, blank=True, default="")
    grupos_comparacao = models.JSONField(default=list, blank=True)
    achados = models.JSONField()
    ignorados = models.PositiveIntegerField(default=0)
    importado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    importado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-importado_em", "-pk"]
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=["ativo", "escopo", "origem", "sha256"], name="scanner_relatorio_unico")]


class ArquivoRelatorioScanner(models.Model):
    """Hash de bytes recebidos; não guarda nem reconstitui o arquivo original."""
    relatorio = models.ForeignKey(RelatorioScanner, on_delete=models.PROTECT, related_name='arquivos_origem')
    sha256_arquivo = models.CharField(max_length=64)
    recebido_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recebido_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-recebido_em', '-pk']
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=['relatorio', 'sha256_arquivo'], name='scanner_arquivo_unico')]


class IdentificadoresArquivoScanner(models.Model):
    """PURLs declaradas no arquivo, sem substituir o relatório normalizado."""
    arquivo = models.OneToOneField(ArquivoRelatorioScanner, on_delete=models.CASCADE, related_name='identificadores')
    versao = models.CharField(max_length=40, default='sauron.trivy-purl/1')
    dados = models.JSONField(default=dict)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()


class AliasScanner(models.Model):
    """Par declarado em um arquivo, sem vínculo presumido com o inventário."""
    arquivo = models.ForeignKey(ArquivoRelatorioScanner, on_delete=models.PROTECT, related_name='aliases')
    ghsa = models.CharField(max_length=30, db_index=True)
    cve = models.CharField(max_length=30, db_index=True)
    pacote = models.CharField(max_length=200)
    versao = models.CharField(max_length=200)
    alvo_sha256 = models.CharField(max_length=64, blank=True, default='')
    chave = models.CharField(max_length=64)

    class Meta:
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=['arquivo', 'chave'], name='scanner_alias_unico')]


class RevisaoAliasScanner(models.Model):
    CLASSIFICACOES = [('EQUIVALENTE', 'Equivalência sustentada'), ('NAO_EQUIVALENTE', 'Não equivalente'),
                      ('INCONCLUSIVO', 'Inconclusivo')]
    alias = models.ForeignKey(AliasScanner, on_delete=models.PROTECT, related_name='revisoes')
    classificacao = models.CharField(max_length=20, choices=CLASSIFICACOES)
    justificativa = models.CharField(max_length=500)
    contexto_sha256 = models.CharField(max_length=64)
    confirmacao_id = models.UUIDField(unique=True)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ['-criada_em', '-pk']


class RevisaoAchadoScanner(models.Model):
    CLASSIFICACOES = [("APLICAVEL", "Aplicável"), ("NAO_APLICAVEL", "Não aplicável"), ("INCONCLUSIVO", "Inconclusivo")]
    relatorio = models.ForeignKey(RelatorioScanner, on_delete=models.PROTECT, related_name="revisoes")
    indice = models.PositiveIntegerField()
    classificacao = models.CharField(max_length=20, choices=CLASSIFICACOES)
    justificativa = models.CharField(max_length=500)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em", "-pk"]
        default_permissions = ()


class DecisaoAchadoScanner(models.Model):
    """Decisão humana ligada à revisão específica e à incidência, sem alterar seu estado."""
    DECISOES = [('TRATAR', 'Encaminhar para tratamento'), ('INVESTIGAR', 'Investigar mais'),
                ('NAO_APLICAVEL', 'Considerar não aplicável')]
    revisao = models.ForeignKey(RevisaoAchadoScanner, on_delete=models.PROTECT, related_name='decisoes')
    arquivo = models.ForeignKey(ArquivoRelatorioScanner, null=True, blank=True, on_delete=models.PROTECT, related_name='decisoes')
    incidencia = models.ForeignKey('Incidencia', on_delete=models.PROTECT, related_name='decisoes_scanner')
    decisao = models.CharField(max_length=16, choices=DECISOES)
    justificativa = models.CharField(max_length=500)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criada_em', '-pk']
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=['revisao', 'incidencia'], name='decisao_scanner_revisao_unica')]
