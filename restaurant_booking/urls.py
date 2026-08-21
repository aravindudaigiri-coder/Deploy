from django.contrib import admin
from django.urls import path, include
from bookings.views import home

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', home, name='home'),
    path('accounts/', include('accounts.urls')),
    path('', include('bookings.urls')),  # <--- Changed this from 'bookings/' to '' so the routes match cleanly
]