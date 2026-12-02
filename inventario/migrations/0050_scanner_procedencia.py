from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("inventario", "0049_alter_observacaoimportada_conteudo_sha256_and_more")]

    operations = [
        migrations.AddField(model_name="relatorioscanner", name="formato", field=models.CharField(default="legado", max_length=20)),
        migrations.AddField(model_name="relatorioscanner", name="alvo_sha256", field=models.CharField(blank=True, default="", max_length=64)),
    ]
