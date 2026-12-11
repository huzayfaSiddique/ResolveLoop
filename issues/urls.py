from django.urls import path
from accounts import views as account_views
from . import views

app_name = 'issues'

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.AboutView.as_view(), name='about'),
    path('health/', views.health, name='health'),
    path('dashboard/', account_views.dashboard, name='dashboard'),
    path('management/', views.admin_dashboard, name='admin_dashboard'),
    path('department/', views.manager_dashboard, name='manager_dashboard'),
    path('worker/', views.worker_dashboard, name='worker_dashboard'),
    path('analytics/', views.analytics, name='analytics'),
    path('issues/', views.IssueListView.as_view(), name='issue_list'),
    path('issues/new/', views.IssueCreateView.as_view(), name='issue_create'),
    path('issues/my/', views.MyReportsView.as_view(), name='my_reports'),
    path('issues/affected/', views.AffectedIssuesView.as_view(), name='affected_issues'),
    path('issues/<int:pk>/edit/', views.IssueUpdateView.as_view(), name='issue_edit'),
    path('issues/<int:pk>/delete/', views.IssueDeleteView.as_view(), name='issue_delete'),
    path('issues/<int:pk>/vote/', views.issue_vote, name='issue_vote'),
    path('issues/<int:pk>/route/', views.issue_route, name='issue_route'),
    path('issues/<int:pk>/verify/', views.issue_verify, name='issue_verify'),
    path('issues/<int:pk>/rework/', views.issue_rework, name='issue_rework'),
    path('work-orders/<int:pk>/', views.workorder_detail, name='workorder_detail'),
    path('work-orders/<int:pk>/acknowledge/', views.workorder_acknowledge, name='workorder_acknowledge'),
    path('work-orders/<int:pk>/assign/', views.workorder_assign, name='workorder_assign'),
    path('work-orders/<int:pk>/start/', views.workorder_start, name='workorder_start'),
    path('work-orders/<int:pk>/complete/', views.workorder_complete, name='workorder_complete'),
    path('work-orders/<int:pk>/request/', views.workorder_request, name='workorder_request'),
    path('requests/<int:pk>/review/', views.request_review, name='request_review'),
    path('issues/<int:pk>/', views.IssueDetailView.as_view(), name='issue_detail'),
    path('evidence/<str:kind>/<int:pk>/', views.evidence, name='evidence'),
]
