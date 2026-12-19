from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('inventario', '0062_cenario_proveniencia')]
    operations = [migrations.AddField(
        model_name='limitelogin', name='reservas_pendentes',
        field=models.JSONField(default=list),
    )]
