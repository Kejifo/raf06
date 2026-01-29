from django.test import TestCase, Client
from django.urls import reverse
from .models import Registro, Pedido


class PedidoStockTestCase(TestCase):
	def setUp(self):
		self.client = Client()
		self.reg = Registro.objects.create(sku='TST-001', nombre='Producto Test', stock_actual=5)

	def test_editar_registro_overwrite_entry(self):
		# Crear una entrada inicial
		from .models import Entrada
		ent = Entrada.objects.create(registro=self.reg, cantidad=2, costo='5.00', porcentaje='10')
		self.assertEqual(self.reg.stock_actual, 5)
		# Acceder a la vista de editar registro y sobrescribir
		client = Client()
		url = reverse('editar', args=[self.reg.pk])
		data = {
			'sku': self.reg.sku,
			'nombre': self.reg.nombre,
            
			'stock_actual': self.reg.stock_actual,
			# entrada fields with prefix 'entrada'
			'entrada-cantidad': 4,
			'entrada-costo': '6.00',
			'entrada-porcentaje': '15',
			'entrada-notas': '',
			'overwrite_entry': '1'
		}
		resp = client.post(url, data)
		self.assertEqual(resp.status_code, 302)
		# Verificar que la entrada fue actualizada y stock ajustado por delta (4-2 = +2)
		self.reg.refresh_from_db()
		self.assertEqual(self.reg.stock_actual, 7)

	def test_editar_registro_create_new_entry(self):
		# Crear una entrada inicial
		from .models import Entrada
		Entrada.objects.create(registro=self.reg, cantidad=1, costo='2.00', porcentaje='5')
		client = Client()
		url = reverse('editar', args=[self.reg.pk])
		data = {
			'sku': self.reg.sku,
			'nombre': self.reg.nombre,
            
			'stock_actual': self.reg.stock_actual,
			# new entrada data
			'entrada-cantidad': 3,
			'entrada-costo': '3.00',
			'entrada-porcentaje': '20',
			'entrada-notas': '',
			'create_new_entry': '1'
		}
		resp = client.post(url, data)
		self.assertEqual(resp.status_code, 302)
		self.reg.refresh_from_db()
		# stock incrementado por 3
		self.assertEqual(self.reg.stock_actual, 8)

	def test_pedido_reduce_stock(self):
		# Preparar sesión con pedido temporal
		session = self.client.session
		session['pedido_temp'] = {'registro_id': self.reg.pk, 'cantidad': 3, 'precio_unitario': '10.00'}
		session.save()

		resp = self.client.post(reverse('pedido_checkout'), data={
			'email': 'c@d.com',
			'direccion': 'Calle 1',
			'telefono': '04121234567',
			'metodo_pago': 'pago_movil',
			'referencia': 'REF123'
		})
		# Redirige a success
		self.assertEqual(resp.status_code, 302)
		self.reg.refresh_from_db()
		self.assertEqual(self.reg.stock_actual, 2)
		pedido = Pedido.objects.filter(registro=self.reg).last()
		self.assertIsNotNone(pedido)
		self.assertEqual(int(pedido.cantidad), 3)

	def test_pedido_block_if_insufficient_stock(self):
		session = self.client.session
		session['pedido_temp'] = {'registro_id': self.reg.pk, 'cantidad': 10, 'precio_unitario': '5.00'}
		session.save()

		resp = self.client.post(reverse('pedido_checkout'), data={
			'email': 'c@d.com',
			'direccion': 'Calle 1',
			'telefono': '04121234567',
			'metodo_pago': 'pago_movil',
			'referencia': 'REF123'
		})
		# No redirige, muestra el formulario con error de stock
		self.assertEqual(resp.status_code, 200)
		content = resp.content.decode('utf-8')
		self.assertIn('Stock insuficiente', content)
		# Stock no cambiado
		self.reg.refresh_from_db()
		self.assertEqual(self.reg.stock_actual, 5)

