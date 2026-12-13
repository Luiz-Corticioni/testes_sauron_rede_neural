from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("inventario", "0060_comparacaomontecarlo")]

    operations = [
        migrations.AddField(
            model_name="revisaoobservacao",
            name="versao_relacao",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
