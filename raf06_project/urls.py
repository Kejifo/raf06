from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('raf06.urls')),
    path('', RedirectView.as_view(url='/lista/', permanent=False)),
]