from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('inventario', '0061_revisao_versao_relacao')]
    operations = [migrations.AddField(
        model_name='cenariofinanceiro', name='proveniencia_premissas',
        field=models.JSONField(blank=True, default=dict),
    )]
