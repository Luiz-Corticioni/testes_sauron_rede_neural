"""Registros humanos ligados a uma incidência, independentes de incidentes."""
from django.conf import settings
from django.db import models


class Investigacao(models.Model):
    incidencia = models.ForeignKey('Incidencia', on_delete=models.PROTECT, related_name='investigacoes')
    titulo = models.CharField(max_length=160)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-pk']
        default_permissions = ('view', 'add')


class RegistroInvestigacao(models.Model):
    TIPOS = [('HIPOTESE', 'Hipótese'), ('EVIDENCIA', 'Referência de evidência'),
             ('ANALISE', 'Análise'), ('CONCLUSAO', 'Conclusão')]
    investigacao = models.ForeignKey(Investigacao, on_delete=models.PROTECT, related_name='registros')
    tipo = models.CharField(max_length=16, choices=TIPOS)
    descricao = models.CharField(max_length=2000)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['criado_em', 'pk']
        default_permissions = ('view', 'add')
