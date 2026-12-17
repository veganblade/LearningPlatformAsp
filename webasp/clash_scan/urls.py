from django.urls import path
from . import views

app_name = 'clash_scan'

urlpatterns = [
    path('', views.clash_list, name='clash_list'),
    path('job/<int:pk>/', views.clash_detail, name='clash_detail'),
    path('job/<int:pk>/status/', views.api_job_status, name='api_job_status'),
    path('job/<int:pk>/delete/', views.clash_delete, name='clash_delete'),
    path('job/<int:pk>/export/', views.clash_export, name='clash_export'),
    path('job/<int:pk>/reparse/', views.clash_reparse, name='clash_reparse'),
    path('rules/', views.rules_list, name='rules_list'),
    path('rules/add/', views.rule_add, name='rule_add'),
    path('rules/<int:pk>/delete/', views.rule_delete, name='rule_delete'),
    path('rules/<int:pk>/toggle/', views.rule_toggle, name='rule_toggle'),

    path('my/', views.student_dashboard, name='student_dashboard'),
    path('job/<int:pk>/work/', views.clash_work, name='clash_work'),
]