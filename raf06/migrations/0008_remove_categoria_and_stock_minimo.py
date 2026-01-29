from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('raf06', '0007_alter_pedido_referencia'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='registro',
            name='categoria',
        ),
        migrations.RemoveField(
            model_name='registro',
            name='stock_minimo',
        ),
        migrations.DeleteModel(
            name='Categoria',
        ),
    ]
