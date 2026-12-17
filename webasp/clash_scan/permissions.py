from functools import wraps
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.contrib import messages
from .models import ClashJob, ClashJobAccess


def teacher_or_admin_required(view_func):
    """Пускает только преподов и админов."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if request.user.role not in ('teacher', 'admin'):
            messages.error(request, 'Доступ только для преподавателей и администраторов.')
            return redirect('clash_scan:student_dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


def can_view_clash_job(user, job):
    """Может ли пользователь видеть этот отчёт."""
    if not user.is_authenticated:
        return False
    if user.role in ('teacher', 'admin'):
        return True
    return ClashJobAccess.objects.filter(job=job, student=user).exists()


def can_edit_clash_job(user):
    """Может ли пользователь редактировать/удалять отчёты и правила."""
    return user.is_authenticated and user.role in ('teacher', 'admin')


def can_change_status(user, job):
    """Может ли пользователь менять статусы коллизий в этом отчёте."""
    if not user.is_authenticated:
        return False
    if user.role in ('teacher', 'admin'):
        return True
    return ClashJobAccess.objects.filter(job=job, student=user).exists()