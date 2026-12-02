from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("inventario", "0050_scanner_procedencia")]

    operations = [migrations.AddField(
        model_name="relatorioscanner", name="grupos_comparacao",
        field=models.JSONField(blank=True, default=list),
    )]
