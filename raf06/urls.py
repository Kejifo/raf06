from django.urls import path
from .views import (
    ListarRegistros,
    EditarRegistro,
    ListarEntradas,
    CrearEntrada,
    pedido_inicio,
    producto_por_sku,
    producto_pedido_step1,
    producto_pedir_admin,
    pedido_checkout,
    export_pedido_pdf,
    ListarPedidos,
    export_pedidos_pdf,
    pedido_success,
)

urlpatterns = [
    path('lista/', ListarRegistros.as_view(), name='lista'),
    path('crear/', pedido_inicio, name='crear'),
    path('producto/buscar/', producto_por_sku, name='producto_por_sku'),
    # La creación pública de registros fue removida; creación de productos por admin.
    path('editar/<int:pk>/', EditarRegistro.as_view(), name='editar'),
    path('entradas/', ListarEntradas.as_view(), name='entradas'),
    path('entrada/crear/', CrearEntrada.as_view(), name='crear_entrada'),
    path('producto/<int:pk>/pedir/', producto_pedido_step1, name='producto_pedir'),
    path('producto/<int:pk>/pedir/admin/', producto_pedir_admin, name='producto_pedir_admin'),
    path('pedido/checkout/', pedido_checkout, name='pedido_checkout'),
    path('pedido/success/', pedido_success, name='pedido_success'),
    path('pedidos/', ListarPedidos.as_view(), name='lista_pedidos'),
    path('pedidos/export/pdf/', export_pedidos_pdf, name='pedidos_export_pdf'),
    path('pedidos/<int:pk>/export/pdf/', export_pedido_pdf, name='pedido_export_pdf'),
]