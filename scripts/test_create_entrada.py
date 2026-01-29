from raf06.forms import EntradaForm
from raf06.models import Registro, Entrada

data = {'sku':'NEW-001','nuevo_nombre':'Producto Nuevo','nuevo_categoria':'CatA','cantidad':5,'costo':'2.50','porcentaje':'10','notas':''}
form = EntradaForm(data)
print('VALID', form.is_valid(), form.errors)
if form.is_valid():
    entrada = form.save()
    print('ENTRADA CREATED', entrada.pk, 'REG:', entrada.registro.sku, 'STOCK_AFTER:', entrada.registro.stock_actual)
else:
    print('Form invalid')
