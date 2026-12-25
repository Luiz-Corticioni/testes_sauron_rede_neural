from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('inventario', '0063_limite_login_reservas')]

    operations = [
        migrations.CreateModel(
            name='AvisoSBOM',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('identificador', models.CharField(db_index=True, max_length=30)),
                ('cves_referenciadas', models.JSONField(default=list)),
                ('item', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='avisos_indexados', to='inventario.itemsbom')),
            ],
            options={'default_permissions': (), 'constraints': [models.UniqueConstraint(fields=('item', 'identificador'), name='aviso_sbom_item_id_unico')]},
        ),
    ]
