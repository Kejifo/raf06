import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'raf06_project.settings')
django.setup()
from django.core.management import call_command

# Asegurar que las migraciones están aplicadas para poder usar el script directamente
try:
    call_command('migrate', verbosity=0)
except Exception:
    pass

from raf06.models import Categoria, Registro
from raf06.forms import RegistroForm


def demo():
    # Crear o recuperar categoría de prueba
    c, _ = Categoria.objects.get_or_create(nombre='Resistor')
    # Borrar registros de prueba previos
    Registro.objects.filter(sku__startswith='TEST-').delete()

    # Crear un registro de prueba con SKU inmutable
    r = Registro.objects.create(sku='TEST-001', nombre='Resistor 10k', categoria=c, stock_actual=50)
    print('Creado SKU:', r.sku)

    # Intentar modificar el SKU usando el formulario de edición
    post_data = {
        'sku': 'TEST-999',  # intento de modificar SKU
        'nombre': 'Resistor 10k mod',
        'categoria': str(c.id),
        'stock_actual': '60',
    }

    form = RegistroForm(post_data, instance=r)
    print('Form fields disabled:', form.fields['sku'].disabled)
    print('Validando formulario...')
    if form.is_valid():
        updated = form.save()
        print('Formulario válido. SKU después de guardar:', updated.sku)
    else:
        print('Errores en formulario:', form.errors)

    # Recuperar desde DB y mostrar SKU final
    r.refresh_from_db()
    print('SKU en DB:', r.sku)
    print('Nombre en DB:', r.nombre)


if __name__ == '__main__':
    demo()
