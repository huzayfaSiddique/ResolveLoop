from django.urls import path
from . import views

app_name = 'issues'

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.AboutView.as_view(), name='about'),
    path('health/', views.health, name='health'),
]
