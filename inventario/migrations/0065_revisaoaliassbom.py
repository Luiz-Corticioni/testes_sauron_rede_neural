from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('inventario', '0064_avisosbom'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [migrations.CreateModel(
        name='RevisaoAliasSBOM',
        fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('cve_id', models.CharField(max_length=30)),
            ('classificacao', models.CharField(choices=[('EQUIVALENTE', 'Equivalência sustentada'), ('NAO_EQUIVALENTE', 'Não equivalente'), ('INCONCLUSIVO', 'Inconclusivo')], max_length=20)),
            ('justificativa', models.CharField(max_length=500)),
            ('contexto_sha256', models.CharField(max_length=64)),
            ('confirmacao_id', models.UUIDField(unique=True)),
            ('autor', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ('aviso', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='revisoes_alias', to='inventario.avisosbom')),
            ('criada_em', models.DateTimeField(auto_now_add=True)),
        ],
        options={'default_permissions': (), 'ordering': ['-criada_em', '-pk']},
    )]
