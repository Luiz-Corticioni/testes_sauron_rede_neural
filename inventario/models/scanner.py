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
