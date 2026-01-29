from django.contrib import admin
from .models import Registro


@admin.register(Registro)
class RegistroAdmin(admin.ModelAdmin):
	list_display = ('sku', 'nombre', 'stock_actual')
	search_fields = ('sku', 'nombre')
    
	def get_readonly_fields(self, request, obj=None):
		# Hacer `sku` solo lectura al editar un objeto; al crear, permitir escribir.
		if obj:  # editing an existing object
			return ('sku',)
		return ()

from .models import Entrada, Pedido


@admin.register(Entrada)
class EntradaAdmin(admin.ModelAdmin):
	list_display = ('registro', 'cantidad', 'costo', 'porcentaje', 'total_a_vender', 'fecha')
	list_filter = ('fecha',)
	search_fields = ('registro__sku', 'registro__nombre')


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
	list_display = ('id', 'registro', 'cantidad', 'precio_unitario', 'total', 'metodo_pago', 'creado_en')
	search_fields = ('registro__sku', 'email', 'telefono', 'referencia')
	list_filter = ('metodo_pago', 'creado_en')
