"""Premissas explícitas para uma análise financeira de interrupção de serviço."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from datetime import date

GRUPOS_PREMISSAS = {'probabilidade': 'Probabilidade', 'duracao': 'Duração', 'custos': 'Custos'}
CONFIANCA_PREMISSAS = [('NAO_INFORMADA', 'Não informada'), ('BAIXA', 'Baixa'), ('MEDIA', 'Média'), ('ALTA', 'Alta')]
QUALIDADE_PREMISSAS = [("SIMULADO", "Fictício ou demonstrativo"), ("ESTIMADO", "Estimativa fundamentada"),
                      ("MEDIDO", "Observação medida")]


def erro_proveniencia(item):
    if (not isinstance(item, dict) or set(item) != {'origem', 'qualidade', 'responsavel', 'data', 'confianca'}
            or not isinstance(item['qualidade'], str) or item['qualidade'] not in dict(QUALIDADE_PREMISSAS)
            or not isinstance(item['confianca'], str) or item['confianca'] not in dict(CONFIANCA_PREMISSAS)
            or not isinstance(item['origem'], str) or not item['origem'].strip() or len(item['origem']) > 300
            or not isinstance(item['responsavel'], str) or not item['responsavel'].strip() or len(item['responsavel']) > 120):
        return 'Informe origem, tipo, responsável e data válidos para cada grupo.'
    try:
        data = date.fromisoformat(item['data'])
    except (ValueError, TypeError):
        return 'Data de proveniência inválida.'
    return 'A data de proveniência não pode estar no futuro.' if data > timezone.localdate() else ''


class CenarioFinanceiro(models.Model):
    QUALIDADE = QUALIDADE_PREMISSAS
    nome = models.CharField(max_length=120)
    ativo = models.ForeignKey("Ativo", on_delete=models.PROTECT, related_name="cenarios_financeiros")
    descricao = models.CharField(max_length=500, help_text="Cenário, processo de negócio e limites da análise.")
    probabilidade = models.DecimalField(max_digits=7, decimal_places=6, validators=[MinValueValidator(0), MaxValueValidator(1)], help_text="Hipótese de ocorrência neste cenário em 30 dias, de 0 a 1; não é EPSS.")
    probabilidade_apos = models.DecimalField(max_digits=7, decimal_places=6, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(1)], help_text="Opcional: hipótese após o controle, de 0 a 1; não calculada automaticamente.")
    controle = models.CharField(max_length=200, blank=True, help_text="Controle comparado e justificativa resumida da hipótese após sua aplicação.")
    horas_min = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(720)])
    horas_moda = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(720)])
    horas_max = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(720)])
    custo_hora = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(1000000000)], help_text="R$ de perda incremental por hora, sem contar receitas ou custos duas vezes.")
    custo_adicional = models.DecimalField(max_digits=16, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(1000000000000)], help_text="R$ adicionais por incidente, não incluídos no custo por hora; informe 0 somente quando aplicável.")
    funcionarios_afetados = models.PositiveIntegerField(null=True, blank=True, validators=[MaxValueValidator(100000000)], help_text="Contexto declarado; não altera automaticamente o cálculo.")
    contas_privilegiadas = models.PositiveIntegerField(null=True, blank=True, validators=[MaxValueValidator(100000000)], help_text="Quantidade agregada relevante; não altera automaticamente a probabilidade.")
    origem = models.CharField(max_length=300, help_text="Origem e justificativa das premissas; não inclua credenciais ou dados pessoais.")
    qualidade = models.CharField(max_length=10, choices=QUALIDADE)
    data_referencia = models.DateField(help_text="Data de referência das premissas.")
    proveniencia_premissas = models.JSONField(default=dict, blank=True)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em", "-pk"]
        default_permissions = ("view", "add")

    def clean(self):
        super().clean()
        dados = self.proveniencia_premissas
        if not isinstance(dados, dict) or set(dados) - set(GRUPOS_PREMISSAS):
            raise ValidationError({'proveniencia_premissas': 'Grupos de proveniência inválidos.'})
        for item in dados.values():
            erro = erro_proveniencia(item)
            if erro:
                raise ValidationError({'proveniencia_premissas': erro})
        if all(v is not None for v in (self.horas_min, self.horas_moda, self.horas_max)) and not self.horas_min < self.horas_moda < self.horas_max:
            raise ValidationError("A duração exige mínima < mais provável < máxima, dentro de 30 dias.")
        if self.data_referencia and self.data_referencia > timezone.localdate():
            raise ValidationError({"data_referencia": "A data de referência não pode estar no futuro."})
        if (self.probabilidade_apos is not None) != bool(self.controle.strip()):
            raise ValidationError("Para comparar, informe tanto o controle quanto a probabilidade após ele.")

    def proveniencias_exibicao(self):
        resultado = []
        dados = self.proveniencia_premissas
        for chave, nome in GRUPOS_PREMISSAS.items():
            if not isinstance(dados, dict) or set(dados) - set(GRUPOS_PREMISSAS):
                resultado.append({'grupo': nome, 'disponivel': False, 'invalida': True})
                continue
            if chave not in dados:
                resultado.append({'grupo': nome, 'disponivel': False})
                continue
            valor = dados[chave]
            if erro_proveniencia(valor):
                resultado.append({'grupo': nome, 'disponivel': False, 'invalida': True})
                continue
            resultado.append({'grupo': nome, 'disponivel': True, **valor,
                'tipo': dict(self.QUALIDADE).get(valor['qualidade'], 'Não informado'),
                'confianca_rotulo': dict(CONFIANCA_PREMISSAS).get(valor['confianca'], 'Não informada'),
                'idade_dias': (timezone.localdate() - date.fromisoformat(valor['data'])).days})
        return resultado


class ExecucaoSensibilidade(models.Model):
    cenario = models.ForeignKey(CenarioFinanceiro, on_delete=models.PROTECT, related_name="execucoes_sensibilidade")
    documento = models.JSONField()
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em", "-pk"]
        default_permissions = ()
