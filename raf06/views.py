from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, CreateView, UpdateView
from django.db.models import Q, F
from django.urls import reverse_lazy
from django.http import HttpResponse
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from io import BytesIO

from .models import Registro, Entrada, Pedido
from .forms import (
    RegistroForm,
    EntradaForm,
    EntradaEditForm,
    PedidoStep1Form,
    PedidoContactoForm,
    PedidoBySkuForm,
    PedidoStep1ClientForm,
)

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter
    REPORTLAB_AVAILABLE = True
except Exception:
    REPORTLAB_AVAILABLE = False


class ListarRegistros(ListView):
    model = Registro
    template_name = 'raf06/lista.html'
    context_object_name = 'registros'

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.request.GET.get('q')
        if query:
            queryset = queryset.filter(Q(nombre__icontains=query) | Q(sku__icontains=query))
        return queryset


class EditarRegistro(UpdateView):
    model = Registro
    form_class = RegistroForm
    template_name = 'raf06/formulario.html'
    success_url = reverse_lazy('lista')

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()
        registro_form = self.get_form(self.get_form_class())
        last_entrada = self.object.entradas.order_by('-fecha').first()
        if last_entrada:
            entrada_form = EntradaEditForm(instance=last_entrada, prefix='entrada')
        else:
            entrada_form = EntradaEditForm(prefix='entrada')
        return render(request, self.template_name, {'form': registro_form, 'entrada_form': entrada_form, 'last_entrada': last_entrada})

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()

        if 'delete_registro' in request.POST:
            self.object.delete()
            messages.success(request, 'Registro eliminado correctamente.')
            return redirect(self.success_url)

        registro_form = RegistroForm(request.POST, instance=self.object)
        last_entrada = self.object.entradas.order_by('-fecha').first()
        entrada_form = EntradaEditForm(request.POST, instance=last_entrada, prefix='entrada')

        original_old_cantidad = last_entrada.cantidad if last_entrada else 0

        action_create_new = 'create_new_entry' in request.POST
        action_overwrite = 'overwrite_entry' in request.POST

        valid_reg = registro_form.is_valid()
        valid_ent = entrada_form.is_valid()

        if not valid_reg:
            return render(request, self.template_name, {'form': registro_form, 'entrada_form': entrada_form, 'last_entrada': last_entrada})

        registro = registro_form.save()

        if action_create_new and valid_ent:
            nueva = entrada_form.save(commit=False)
            nueva.pk = None
            nueva.registro = registro
            nueva.save()
            registro.stock_actual = F('stock_actual') + nueva.cantidad
            registro.save()
            messages.success(request, 'Se creó una nueva entrada y se actualizó el stock.')
            return redirect(self.success_url)

        if action_overwrite and valid_ent and last_entrada:
            nueva = entrada_form.save(commit=False)
            nueva.registro = registro
            nueva.save()
            delta = nueva.cantidad - original_old_cantidad
            registro.stock_actual = F('stock_actual') + delta
            registro.save()
            messages.success(request, 'Última entrada actualizada y stock ajustado.')
            return redirect(self.success_url)

        if not action_create_new and not action_overwrite:
            messages.success(request, 'Registro actualizado.')
            return redirect(self.success_url)

        return render(request, self.template_name, {'form': registro_form, 'entrada_form': entrada_form, 'last_entrada': last_entrada})


class ListarEntradas(ListView):
    model = Entrada
    template_name = 'raf06/entradas.html'
    context_object_name = 'entradas'

    def get_queryset(self):
        return super().get_queryset().select_related('registro')


class CrearEntrada(CreateView):
    model = Entrada
    form_class = EntradaForm
    template_name = 'raf06/entrada_form.html'
    success_url = reverse_lazy('entradas')

    def form_valid(self, form):
        resp = super().form_valid(form)
        entrada = self.object

        registro = None
        registro_id = getattr(entrada, 'registro_id', None)
        if registro_id:
            try:
                registro = entrada.registro
            except Exception:
                registro = None

        if not registro and hasattr(form, 'cleaned_data'):
            sku = form.cleaned_data.get('sku')
            nombre = form.cleaned_data.get('nuevo_nombre')
            if sku:
                from .models import Registro
                sku_up = sku.upper()
                registro_obj, created = Registro.objects.get_or_create(
                    sku=sku_up,
                    defaults={'nombre': nombre or sku_up}
                )
                if not created and nombre:
                    registro_obj.nombre = nombre
                    registro_obj.save()
                entrada.registro = registro_obj
                entrada.save()
                registro = registro_obj

        if registro:
            registro.stock_actual = F('stock_actual') + entrada.cantidad
            registro.save()

        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['registros'] = Registro.objects.all().values('sku', 'nombre')
        return ctx


def producto_pedido_step1(request, pk):
    registro = get_object_or_404(Registro, pk=pk)
    last_entrada = registro.entradas.order_by('-fecha').first()
    initial_price = last_entrada.total_a_vender if last_entrada else 0
    if request.method == 'POST':
        form = PedidoStep1ClientForm(request.POST, initial={'precio_unitario': initial_price})
        if form.is_valid():
            request.session['pedido_temp'] = {'registro_id': registro.pk, 'cantidad': form.cleaned_data['cantidad'], 'precio_unitario': str(initial_price)}
            return redirect('pedido_checkout')
    else:
        form = PedidoStep1ClientForm(initial={'precio_unitario': initial_price})
    return render(request, 'raf06/producto.html', {'registro': registro, 'form': form})


@staff_member_required
def producto_pedir_admin(request, pk):
    registro = get_object_or_404(Registro, pk=pk)
    if request.method == 'POST':
        form = PedidoStep1Form(request.POST)
        if form.is_valid():
            request.session['pedido_temp'] = {'registro_id': registro.pk, 'cantidad': form.cleaned_data['cantidad'], 'precio_unitario': str(form.cleaned_data['precio_unitario'])}
            return redirect('pedido_checkout')
    else:
        last_entrada = registro.entradas.order_by('-fecha').first()
        initial_price = last_entrada.total_a_vender if last_entrada else 0
        form = PedidoStep1Form(initial={'precio_unitario': initial_price})
    return render(request, 'raf06/producto.html', {'registro': registro, 'form': form, 'is_admin_view': True})


def pedido_checkout(request):
    temp = request.session.get('pedido_temp')
    if not temp:
        messages.error(request, 'No hay ningún pedido en proceso. Por favor, inicie uno nuevo.')
        return redirect('crear')
    registro = get_object_or_404(Registro, pk=temp['registro_id'])
    if request.method == 'POST':
        form = PedidoContactoForm(request.POST)
        if form.is_valid():
            pedido = form.save(commit=False)
            pedido.registro = registro
            pedido.cantidad = temp['cantidad']
            pedido.precio_unitario = temp['precio_unitario']
            try:
                cantidad = int(pedido.cantidad)
            except Exception:
                cantidad = 0
            if registro.stock_actual < cantidad:
                form.add_error(None, f'Stock insuficiente. Stock actual: {registro.stock_actual}')
                return render(request, 'raf06/pedido_checkout.html', {'registro': registro, 'temp': temp, 'form': form})

            pedido.save()
            # actualizar stock en una sola operación
            registro.stock_actual = F('stock_actual') - cantidad
            registro.save()
            try:
                del request.session['pedido_temp']
            except KeyError:
                pass
            return redirect('pedido_success')
    else:
        form = PedidoContactoForm()
    return render(request, 'raf06/pedido_checkout.html', {'registro': registro, 'temp': temp, 'form': form})


def pedido_success(request):
    return render(request, 'raf06/pedido_success.html')


class ListarPedidos(ListView):
    model = Pedido
    template_name = 'raf06/pedidos.html'
    context_object_name = 'pedidos'

    def get_queryset(self):
        return super().get_queryset().select_related('registro').order_by('-creado_en')


@staff_member_required
def export_pedidos_pdf(request):
    if not REPORTLAB_AVAILABLE:
        return HttpResponse('reportlab no está instalado. Instala con: pip install reportlab', status=500)
    pedidos = Pedido.objects.select_related('registro').order_by('-creado_en')
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    y = height - 50
    p.setFont('Helvetica-Bold', 14)
    p.drawString(50, y, 'Lista de Pedidos')
    y -= 30
    p.setFont('Helvetica', 10)
    for pedido in pedidos:
        lines = [
            f'Pedido #{pedido.pk} - {pedido.registro.sku} - {pedido.registro.nombre}',
            f'Cantidad: {pedido.cantidad}  Precio unitario: {pedido.precio_unitario}  Total: {pedido.total}',
            f'Cliente: {pedido.email}  Tel: {pedido.telefono}',
            f'Dirección: {pedido.direccion}',
            f'Pago: {pedido.get_metodo_pago_display()}  Ref: {pedido.referencia}',
            f'Fecha: {pedido.creado_en.strftime("%Y-%m-%d %H:%M")}']
        for line in lines:
            p.drawString(50, y, line)
            y -= 14
            if y < 50:
                p.showPage()
                y = height - 50
                p.setFont('Helvetica', 10)
        y -= 10
    p.save()
    pdf = buffer.getvalue()
    buffer.close()
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="pedidos.pdf"'
    response.write(pdf)
    return response


@staff_member_required
def export_pedido_pdf(request, pk):
    if not REPORTLAB_AVAILABLE:
        return HttpResponse('reportlab no está instalado. Instala con: pip install reportlab', status=500)
    try:
        pedido = Pedido.objects.select_related('registro').get(pk=pk)
    except Pedido.DoesNotExist:
        return HttpResponse('Pedido no encontrado', status=404)
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    y = height - 50
    p.setFont('Helvetica-Bold', 14)
    p.drawString(50, y, f'Pedido #{pedido.pk}')
    y -= 30
    p.setFont('Helvetica', 10)
    lines = [
        f'Producto: {pedido.registro.sku} - {pedido.registro.nombre}',
        f'Cantidad: {pedido.cantidad}  Precio unitario: {pedido.precio_unitario}  Total: {pedido.total}',
        f'Cliente: {pedido.email}  Tel: {pedido.telefono}',
        f'Dirección: {pedido.direccion}',
        f'Pago: {pedido.get_metodo_pago_display()}  Ref: {pedido.referencia}',
        f'Fecha: {pedido.creado_en.strftime("%Y-%m-%d %H:%M")}']
    for line in lines:
        p.drawString(50, y, line)
        y -= 14
        if y < 50:
            p.showPage()
            y = height - 50
            p.setFont('Helvetica', 10)
    p.save()
    pdf = buffer.getvalue()
    buffer.close()
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="pedido_{pedido.pk}.pdf"'
    response.write(pdf)
    return response


@staff_member_required
def producto_pedir_admin(request, pk):
    registro = get_object_or_404(Registro, pk=pk)
    if request.method == 'POST':
        form = PedidoStep1Form(request.POST)
        if form.is_valid():
            request.session['pedido_temp'] = {
                'registro_id': registro.pk,
                'cantidad': form.cleaned_data['cantidad'],
                'precio_unitario': str(form.cleaned_data['precio_unitario'])
            }
            return redirect('pedido_checkout')
    else:
        last_entrada = registro.entradas.order_by('-fecha').first()
        initial_price = last_entrada.total_a_vender if last_entrada else 0
        form = PedidoStep1Form(initial={'precio_unitario': initial_price})
    return render(request, 'raf06/producto.html', {'registro': registro, 'form': form, 'is_admin_view': True})


# Nota: la lógica de checkout está definida anteriormente; aquí se evitó duplicar la función.


def pedido_success(request):
    return render(request, 'raf06/pedido_success.html')


class ListarPedidos(ListView):
    model = Pedido
    template_name = 'raf06/pedidos.html'
    context_object_name = 'pedidos'

    def get_queryset(self):
        return super().get_queryset().select_related('registro').order_by('-creado_en')


@staff_member_required
def export_pedidos_pdf(request):
    if not REPORTLAB_AVAILABLE:
        return HttpResponse('reportlab no está instalado. Instala con: pip install reportlab', status=500)
    pedidos = Pedido.objects.select_related('registro').order_by('-creado_en')
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    y = height - 50
    p.setFont('Helvetica-Bold', 14)
    p.drawString(50, y, 'Lista de Pedidos')
    y -= 30
    p.setFont('Helvetica', 10)
    for pedido in pedidos:
        lines = [
            f'Pedido #{pedido.pk} - {pedido.registro.sku} - {pedido.registro.nombre}',
            f'Cantidad: {pedido.cantidad}  Precio unitario: {pedido.precio_unitario}  Total: {pedido.total}',
            f'Cliente: {pedido.email}  Tel: {pedido.telefono}',
            f'Dirección: {pedido.direccion}',
            f'Pago: {pedido.get_metodo_pago_display()}  Ref: {pedido.referencia}',
            f'Fecha: {pedido.creado_en.strftime("%Y-%m-%d %H:%M")}'
        ]
        for line in lines:
            p.drawString(50, y, line)
            y -= 14
            if y < 50:
                p.showPage()
                y = height - 50
                p.setFont('Helvetica', 10)
        y -= 10
    p.save()
    pdf = buffer.getvalue()
    buffer.close()
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="pedidos.pdf"'
    response.write(pdf)
    return response


@staff_member_required
def export_pedido_pdf(request, pk):
    if not REPORTLAB_AVAILABLE:
        return HttpResponse('reportlab no está instalado. Instala con: pip install reportlab', status=500)
    try:
        pedido = Pedido.objects.select_related('registro').get(pk=pk)
    except Pedido.DoesNotExist:
        return HttpResponse('Pedido no encontrado', status=404)
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    y = height - 50
    p.setFont('Helvetica-Bold', 14)
    p.drawString(50, y, f'Pedido #{pedido.pk}')
    y -= 30
    p.setFont('Helvetica', 10)
    lines = [
        f'Producto: {pedido.registro.sku} - {pedido.registro.nombre}',
        f'Cantidad: {pedido.cantidad}  Precio unitario: {pedido.precio_unitario}  Total: {pedido.total}',
        f'Cliente: {pedido.email}  Tel: {pedido.telefono}',
        f'Dirección: {pedido.direccion}',
        f'Pago: {pedido.get_metodo_pago_display()}  Ref: {pedido.referencia}',
        f'Fecha: {pedido.creado_en.strftime("%Y-%m-%d %H:%M")}']
    for line in lines:
        p.drawString(50, y, line)
        y -= 14
        if y < 50:
            p.showPage()
            y = height - 50
            p.setFont('Helvetica', 10)
    p.save()
    pdf = buffer.getvalue()
    buffer.close()
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="pedido_{pedido.pk}.pdf"'
    response.write(pdf)
    return response


def export_pedido_pdf(request, pk):
    if not REPORTLAB_AVAILABLE:
        return HttpResponse('reportlab no está instalado. Instala con: pip install reportlab', status=500)
    try:
        pedido = Pedido.objects.select_related('registro').get(pk=pk)
    except Pedido.DoesNotExist:
        return HttpResponse('Pedido no encontrado', status=404)
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    y = height - 50
    p.setFont('Helvetica-Bold', 14)
    p.drawString(50, y, f'Pedido #{pedido.pk}')
    y -= 30
    p.setFont('Helvetica', 10)
    lines = [
        f'Producto: {pedido.registro.sku} - {pedido.registro.nombre}',
        f'Cantidad: {pedido.cantidad}  Precio unitario: {pedido.precio_unitario}  Total: {pedido.total}',
        f'Cliente: {pedido.email}  Tel: {pedido.telefono}',
        f'Dirección: {pedido.direccion}',
        f'Pago: {pedido.get_metodo_pago_display()}  Ref: {pedido.referencia}',
        f'Fecha: {pedido.creado_en.strftime("%Y-%m-%d %H:%M")}'
    ]
    for line in lines:
        p.drawString(50, y, line)
        y -= 14
        if y < 50:
            p.showPage()
            y = height - 50
            p.setFont('Helvetica', 10)
    p.save()
    pdf = buffer.getvalue()
    buffer.close()
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="pedido_{pedido.pk}.pdf"'
    response.write(pdf)
    return response

def pedido_inicio(request):
    # Lista productos y permite iniciar el flujo de pedido (acede desde 'Introducir Registro')
    registros_qs = Registro.objects.all().prefetch_related('entradas')
    registros = []
    for r in registros_qs:
        last = r.entradas.order_by('-fecha').first()
        last_price = last.total_a_vender if last else None
        registros.append({'registro': r, 'last_precio': last_price})
    from .forms import PedidoBySkuForm
    sku_form = PedidoBySkuForm()
    return render(request, 'raf06/pedido_inicio.html', {'registros': registros, 'sku_form': sku_form})


def producto_por_sku(request):
    # Busca un registro por SKU (case-insensitive) y redirige al flujo de pedido
    if request.method == 'POST':
        from .forms import PedidoBySkuForm
        form = PedidoBySkuForm(request.POST)
        if form.is_valid():
            sku = form.cleaned_data['sku'].upper()
            try:
                registro = Registro.objects.get(sku__iexact=sku)
                return redirect('producto_pedir', pk=registro.pk)
            except Registro.DoesNotExist:
                # No crear nuevos registros desde el flujo de pedido: informar y volver a lista de pedidos
                messages.error(request, f'Producto con SKU {sku} no encontrado.')
                return redirect('crear')
    return redirect('crear')