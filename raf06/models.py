from django.db import models
from decimal import Decimal


class Categoria(models.Model):
    nombre = models.CharField(max_length=200, unique=True)

    def __str__(self):
        return self.nombre


class Registro(models.Model):
    sku = models.CharField(max_length=50, unique=True)
    nombre = models.CharField(max_length=200)
    # Restauramos los campos que algunos scripts/tests esperan
    categoria = models.ForeignKey(Categoria, null=True, blank=True, on_delete=models.CASCADE, related_name='registros')
    stock_actual = models.IntegerField(default=0)
    stock_minimo = models.IntegerField(default=5)

    def __str__(self):
        return f"{self.sku} - {self.nombre}"


class Entrada(models.Model):
    registro = models.ForeignKey(Registro, on_delete=models.CASCADE, related_name='entradas')
    cantidad = models.PositiveIntegerField()
    costo = models.DecimalField(max_digits=10, decimal_places=2)
    precio_venta = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), blank=True)
    notas = models.TextField(blank=True)
    fecha = models.DateTimeField(auto_now_add=True)
    porcentaje = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    total_a_vender = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    def __str__(self):
        return f"Entrada {self.registro.sku} x{self.cantidad} @ {self.costo}"

    def save(self, *args, **kwargs):
        # Calcular total a vender como costo * (1 + porcentaje/100)
        try:
            pct = Decimal(self.porcentaje) / Decimal('100')
        except Exception:
            pct = Decimal('0')
        self.total_a_vender = (Decimal(self.costo) * (Decimal('1') + pct)).quantize(Decimal('0.01'))
        super().save(*args, **kwargs)


class Pedido(models.Model):
    METODOS = (
        ('pago_movil', 'Pago Móvil'),
        ('binance', 'Binance'),
        ('efectivo', 'Efectivo'),
    )

    registro = models.ForeignKey(Registro, on_delete=models.CASCADE, related_name='pedidos')
    cantidad = models.PositiveIntegerField()
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=12, decimal_places=2, blank=True)

    # Datos del cliente
    email = models.EmailField()
    direccion = models.CharField(max_length=300)
    telefono = models.CharField(max_length=50)
    metodo_pago = models.CharField(max_length=20, choices=METODOS)
    referencia = models.CharField(max_length=200, blank=True)

    creado_en = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Pedido #{self.pk} - {self.registro.sku} x{self.cantidad}"

    def save(self, *args, **kwargs):
        # Calcular total
        try:
            self.total = (Decimal(self.precio_unitario) * Decimal(self.cantidad)).quantize(Decimal('0.01'))
        except Exception:
            self.total = Decimal('0.00')
        super().save(*args, **kwargs)