from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('raf06', '0009_alter_entrada_precio_venta'),
    ]

    operations = [
        migrations.CreateModel(
            name='Categoria',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nombre', models.CharField(max_length=200, unique=True)),
            ],
        ),
        migrations.AddField(
            model_name='registro',
            name='categoria',
            field=models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.CASCADE, related_name='registros', to='raf06.categoria'),
        ),
        migrations.AddField(
            model_name='registro',
            name='stock_minimo',
            field=models.IntegerField(default=5),
        ),
    ]
