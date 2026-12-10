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
    path('issues/', views.IssueListView.as_view(), name='issue_list'),
    path('issues/new/', views.IssueCreateView.as_view(), name='issue_create'),
    path('issues/my/', views.MyReportsView.as_view(), name='my_reports'),
    path('issues/affected/', views.AffectedIssuesView.as_view(), name='affected_issues'),
    path('issues/<int:pk>/edit/', views.IssueUpdateView.as_view(), name='issue_edit'),
    path('issues/<int:pk>/delete/', views.IssueDeleteView.as_view(), name='issue_delete'),
    path('issues/<int:pk>/vote/', views.issue_vote, name='issue_vote'),
    path('issues/<int:pk>/', views.IssueDetailView.as_view(), name='issue_detail'),
    path('evidence/<str:kind>/<int:pk>/', views.evidence, name='evidence'),
]
