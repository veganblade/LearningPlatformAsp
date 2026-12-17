from django.contrib import admin
from django.urls import path, include
from main.views import CustomLoginView
from django.contrib.auth import views as auth_views
from main import views as main_views
from django.conf import settings
from django.conf.urls.static import static
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve
from django.urls import re_path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('main.urls')),

    # PDF SCAN — загрузка PDF и очередь заданий (обработка на отдельной ВМ)
    path('pdf-scan/', include('pdf_scan.urls')),
    
    # АВТОРИЗАЦИЯ
    path('login/', CustomLoginView.as_view(), name='login'),  # Используем кастомный view
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('profile/', main_views.profile_view, name='profile'),

    # Сброс пароля
    path('password-reset/',
         auth_views.PasswordResetView.as_view(
             template_name='registration/password_reset_form.html',
             email_template_name='registration/password_reset_email.html',
             subject_template_name='registration/password_reset_subject.txt',
         ),
         name='password_reset'),

    path('password-reset/done/',
         auth_views.PasswordResetDoneView.as_view(
             template_name='registration/password_reset_done.html'
         ),
         name='password_reset_done'),

    path('reset/<uidb64>/<token>/',
         auth_views.PasswordResetConfirmView.as_view(
             template_name='registration/password_reset_confirm.html'
         ),
         name='password_reset_confirm'),

    path('reset/done/',
         auth_views.PasswordResetCompleteView.as_view(
             template_name='registration/password_reset_complete.html'
         ),
         name='password_reset_complete'),

    path('clash-scan/', include('clash_scan.urls')),
] + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

urlpatterns += [
    re_path(r'^static_external/(?P<path>.*)$', serve, {
        'document_root': '/edu-nk-lxc$/AspLearning/static/',
    }),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)