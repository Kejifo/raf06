from django import forms
from .models import Registro

class RegistroForm(forms.ModelForm):
    class Meta:
        model = Registro
        fields = ['sku', 'nombre', 'stock_actual']
        labels = {
            'sku': 'Código SKU',
            'nombre': 'Nombre del Producto',
            'stock_actual': 'Cantidad en Stock',
        }
        widgets = {
            'sku': forms.TextInput(attrs={'placeholder': 'Ej: REF-001'}),
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej: Resistor'}),
        }
    
    def clean_sku(self):
        sku = self.cleaned_data.get('sku')
        # Si estamos editando (ya existe instancia) y el campo no viene en cleaned_data,
        # devolvemos el SKU original para que no pueda modificarse.
        if not sku and getattr(self, 'instance', None) and getattr(self.instance, 'pk', None):
            return self.instance.sku
        if sku:
            return sku.upper()
        return sku

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Si la forma se instancia con una instancia existente, deshabilitamos el campo SKU
        # para que el usuario no lo pueda cambiar desde la UI.
        if getattr(self, 'instance', None) and getattr(self.instance, 'pk', None):
            self.fields['sku'].disabled = True


from .models import Entrada


class EntradaForm(forms.ModelForm):
    # Campos auxiliares para permitir crear/ligar un Registro desde la misma forma
    sku = forms.CharField(
        max_length=50,
        required=False,
        label='Código SKU (nuevo o existente)',
        widget=forms.TextInput(attrs={'placeholder': 'Ej: REF-001', 'list': 'sku_list', 'autocomplete': 'off'})
    )
    nuevo_nombre = forms.CharField(max_length=200, required=False, label='Nombre del producto (si es nuevo)')
    # Eliminado campo de categoría; ya no se maneja categoría

    class Meta:
        model = Entrada
        # Eliminamos `precio_venta`: ahora se usa `porcentaje` para calcular `total_a_vender`
        fields = ['registro', 'cantidad', 'costo', 'porcentaje', 'notas']
        labels = {
            'registro': 'Producto (seleccione si ya existe)',
            'cantidad': 'Cantidad ingresada',
            'costo': 'Costo unitario',
            'porcentaje': 'Porcentaje (%) a aplicar sobre costo',
            'notas': 'Notas (opcional)'
        }
        widgets = {
            'notas': forms.Textarea(attrs={'rows':3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # permitir que el admin ingrese SKU/nombre en lugar de seleccionar un registro
        self.fields['registro'].required = False
        if getattr(self, 'instance', None) and getattr(self.instance, 'pk', None):
            # rellenar los campos auxiliares con datos de la instancia existente
            if self.instance.registro:
                self.fields['sku'].initial = self.instance.registro.sku
                self.fields['nuevo_nombre'].initial = self.instance.registro.nombre

    def clean_cantidad(self):
        cantidad = self.cleaned_data.get('cantidad')
        if cantidad <= 0:
            raise forms.ValidationError('La cantidad debe ser mayor que cero.')
        return cantidad

    def clean(self):
        cleaned = super().clean()
        registro = cleaned.get('registro')
        sku = cleaned.get('sku')
        if not registro and not sku:
            raise forms.ValidationError('Debe seleccionar un producto existente o ingresar un SKU nuevo.')
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        # Si no se seleccionó `registro`, crear o obtener uno por `sku`
        if not instance.registro_id:
            sku = self.cleaned_data.get('sku')
            nombre = self.cleaned_data.get('nuevo_nombre')
            if sku:
                from .models import Registro
                sku_up = sku.upper()
                registro_obj, created = Registro.objects.get_or_create(sku=sku_up, defaults={'nombre': nombre or sku_up})
                # si existe y se indicó un nuevo nombre, intentar actualizar el nombre
                if not created and nombre:
                    registro_obj.nombre = nombre
                    registro_obj.save()
                instance.registro = registro_obj

        # Calcular total_a_vender como costo * (1 + porcentaje/100)
        try:
            from decimal import Decimal
            pct = Decimal(instance.porcentaje) / Decimal('100')
            instance.total_a_vender = (Decimal(instance.costo) * (Decimal('1') + pct)).quantize(Decimal('0.01'))
        except Exception:
            pass

        if commit:
            instance.save()
            # Una vez guardada la entrada, si está vinculada a un registro,
            # actualizamos el stock de dicho registro.
            if instance.registro:
                instance.registro.stock_actual += instance.cantidad
                instance.registro.save()
        return instance


class EntradaEditForm(forms.ModelForm):
    """Formulario mínimo para editar una Entrada existente desde EditarRegistro.
    No incluye campos auxiliares de creación de producto (sku, nuevo_nombre).
    """
    class Meta:
        model = Entrada
        fields = ['cantidad', 'costo', 'porcentaje', 'notas']
        labels = {
            'cantidad': 'Cantidad ingresada',
            'costo': 'Costo unitario',
            'porcentaje': 'Porcentaje (%) a aplicar sobre costo',
            'notas': 'Notas (opcional)'
        }
        widgets = {
            'notas': forms.Textarea(attrs={'rows':3}),
        }

    def clean_cantidad(self):
        cantidad = self.cleaned_data.get('cantidad')
        if cantidad <= 0:
            raise forms.ValidationError('La cantidad debe ser mayor que cero.')
        return cantidad

    def save(self, commit=True):
        instance = super().save(commit=False)
        # recalcular total_a_vender
        try:
            from decimal import Decimal
            pct = Decimal(instance.porcentaje) / Decimal('100')
            instance.total_a_vender = (Decimal(instance.costo) * (Decimal('1') + pct)).quantize(Decimal('0.01'))
        except Exception:
            pass
        if commit:
            instance.save()
        return instance


from .models import Entrada, Pedido
from django.core.validators import RegexValidator


class PedidoStep1Form(forms.Form):
    cantidad = forms.IntegerField(min_value=1, initial=1, label='Cantidad a pedir')
    precio_unitario = forms.DecimalField(max_digits=10, decimal_places=2, label='Precio unitario')


class PedidoBySkuForm(forms.Form):
    sku = forms.CharField(max_length=50, label='Código SKU', widget=forms.TextInput(attrs={'placeholder':'Ej: REF-001'}))


class PedidoStep1ClientForm(forms.Form):
    cantidad = forms.IntegerField(min_value=1, initial=1, label='Cantidad a pedir')
    precio_unitario = forms.DecimalField(max_digits=10, decimal_places=2, label='Precio unitario', required=False)

    def __init__(self, *args, **kwargs):
        initial = kwargs.get('initial', {})
        super().__init__(*args, **kwargs)
        # Mostrar precio pero no permitir editarlo en el formulario cliente
        self.fields['precio_unitario'].disabled = True
        if 'precio_unitario' in initial:
            self.fields['precio_unitario'].initial = initial.get('precio_unitario')


class PedidoContactoForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = ['email', 'direccion', 'telefono', 'metodo_pago', 'referencia']
        widgets = {
            'direccion': forms.Textarea(attrs={'rows':2}),
        }
    telefono = forms.CharField(max_length=50, validators=[RegexValidator(r'^\d+$', 'El teléfono debe contener solo números.')])

    def clean(self):
        cleaned = super().clean()
        metodo = cleaned.get('metodo_pago')
        referencia = cleaned.get('referencia')
        # Si el método es efectivo, la referencia no es obligatoria
        if metodo != 'efectivo' and not referencia:
            self.add_error('referencia', 'El número de referencia es obligatorio cuando no se paga en efectivo.')
        return cleaned