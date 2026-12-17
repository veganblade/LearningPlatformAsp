# main/middleware.py
from django.utils import timezone

class UpdateLastActivityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Обновляем только если прошло более 30 секунд с последнего обновления
            now = timezone.now()
            if not request.user.last_activity or (now - request.user.last_activity).total_seconds() > 30:
                request.user.last_activity = now
                request.user.save(update_fields=['last_activity'])
        response = self.get_response(request)
        return response