import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'raf06_project.settings')
django.setup()
from django.core.management import call_command

# Asegurar que las migraciones están aplicadas para poder usar el script directamente
try:
	call_command('migrate', verbosity=0)
except Exception:
	# En entornos donde no se puede migrar (por ejemplo, permisos), seguimos y fallará con error claro
	pass

from raf06.models import Categoria, Registro, Entrada
from decimal import Decimal


def demo():
	c, _ = Categoria.objects.get_or_create(nombre='Capacitor')
	# Crear producto
	reg, created = Registro.objects.get_or_create(
		sku='PROD-123',
		defaults={
			'nombre': 'Capacitor 10uF',
			'categoria': c,
			'stock_actual': 0,
			'stock_minimo': 5,
		}
	)
	print('Producto creado:', reg.sku)
	# Crear entrada con porcentaje
	entrada = Entrada.objects.create(
		registro=reg,
		cantidad=10,
		costo=Decimal('2.50'),
		porcentaje=Decimal('20'),
		notas='Ingreso inicial'
	)
	print('Entrada creada: cantidad', entrada.cantidad, 'costo', entrada.costo, 'porcentaje', entrada.porcentaje, 'total_a_vender', entrada.total_a_vender)
	# Refrescar producto
	reg.refresh_from_db()
	print('Stock actual del producto:', reg.stock_actual)


if __name__ == '__main__':
    demo()
