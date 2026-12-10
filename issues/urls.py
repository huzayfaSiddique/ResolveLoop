from django.urls import path
from accounts import views as account_views
from . import views

app_name = 'issues'

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.AboutView.as_view(), name='about'),
    path('health/', views.health, name='health'),
    path('dashboard/', account_views.dashboard, name='dashboard'),
    path('management/', account_views.role_dashboard, {'expected_role': 'Super Admin'}, name='admin_dashboard'),
    path('department/', account_views.role_dashboard, {'expected_role': 'Department Manager'}, name='manager_dashboard'),
    path('worker/', account_views.role_dashboard, {'expected_role': 'Worker'}, name='worker_dashboard'),
]
