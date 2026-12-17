from django.urls import path

from . import views, worker_api

app_name = 'pdf_scan'

urlpatterns = [
    path('', views.scan_list, name='scan_list'),
    path('check/', views.tag_check, name='tag_check'),
    path('check/<str:token>/excel/', views.tag_check_excel, name='tag_check_excel'),
    path('check/<str:token>/', views.tag_check, name='tag_check_result'),
    path('check-private/', views.tag_check_private, name='tag_check_private'),
    path('check-private/<str:token>/excel/', views.tag_check_private_excel, name='tag_check_private_excel'),
    path('check-private/<str:token>/', views.tag_check_private, name='tag_check_private_result'),
    path('queue.json', views.api_my_jobs, name='api_my_jobs'),
    path('prefs.json', views.api_scan_prefs, name='api_scan_prefs'),

    # --- Внутренний API для обработчика на ВМ (см. worker_api.py) ---
    # Эти пути должны быть ВЫШЕ '<int:pk>/', иначе Django воспримет
    # слова claim и queue-summary как номер задания.
    path('internal/worker/jobs/claim/', worker_api.claim, name='worker_claim'),
    path('internal/worker/jobs/<int:pk>/source/', worker_api.source, name='worker_source'),
    path('internal/worker/jobs/<int:pk>/progress/', worker_api.progress, name='worker_progress'),
    path('internal/worker/jobs/<int:pk>/complete/', worker_api.complete, name='worker_complete'),
    path('internal/worker/jobs/<int:pk>/', worker_api.job_status, name='worker_job'),
    path('internal/worker/queue-summary/', worker_api.queue_summary, name='worker_queue_summary'),

    path('<int:pk>/', views.scan_detail, name='scan_detail'),
    path('<int:pk>/download/<str:kind>/', views.scan_download, name='scan_download'),
    path('api/scan/<int:pk>/status/', views.api_scan_status, name='api_scan_status'),
]
