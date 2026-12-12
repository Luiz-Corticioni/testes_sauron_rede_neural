"""Comparações financeiras hipotéticas guardadas pelo servidor."""
from django.conf import settings
from django.db import models


class ComparacaoMonteCarlo(models.Model):
    documento = models.JSONField()
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-pk']
        default_permissions = ()
