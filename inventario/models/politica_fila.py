"""Revisões explícitas dos limiares operacionais da fila."""
import math
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class PoliticaFila(models.Model):
    limiar_epss = models.FloatField(validators=[MinValueValidator(0), MaxValueValidator(1)])
    limiar_cvss = models.FloatField(validators=[MinValueValidator(0), MaxValueValidator(10)])
    regras_versao = models.CharField(max_length=40)
    justificativa = models.CharField(max_length=500)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-pk']
        default_permissions = ()
        permissions = [('configurar_politica_fila', 'Pode configurar a política da fila')]

    def clean(self):
        super().clean()
        for nome in ('limiar_epss', 'limiar_cvss'):
            valor = getattr(self, nome)
            if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
                raise ValidationError({nome: 'Informe um número finito.'})
        if not isinstance(self.justificativa, str) or not self.justificativa.strip():
            raise ValidationError({'justificativa': 'Informe a justificativa.'})
        self.justificativa = self.justificativa.strip()
