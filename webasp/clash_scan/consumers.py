import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone
from datetime import timedelta


class ClashJobConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope.get('user')
        if not user or not user.is_authenticated:
            await self.close()
            return

        self.job_id = self.scope['url_route']['kwargs']['job_id']
        self.group_name = f'clash_job_{self.job_id}'

        # Проверяем доступ
        has_access = await self.check_access(user.id, self.job_id)
        if not has_access:
            await self.close()
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        """Слушаем сообщения от клиента (например, ping)."""
        try:
            data = json.loads(text_data)
        except (ValueError, TypeError):
            return
        if data.get('type') == 'ping':
            await self.send(text_data=json.dumps({'type': 'pong'}))

    # === События из группы (broadcast) ===
    async def clash_status_changed(self, event):
        await self.send(text_data=json.dumps({
            'type': 'status_changed',
            'clash_id': event['clash_id'],
            'work_status': event['work_status'],
            'work_status_display': event['work_status_display'],
            'assigned_to': event.get('assigned_to'),
            'assigned_to_name': event.get('assigned_to_name'),
            'comment': event.get('comment', ''),
            'updated_by': event.get('updated_by'),
            'updated_by_name': event.get('updated_by_name'),
            'updated_at': event.get('updated_at'),
        }))

    @database_sync_to_async
    def check_access(self, user_id, job_id):
        from django.contrib.auth import get_user_model
        from .models import ClashJob, ClashJobAccess
        User = get_user_model()
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return False

        # Препод / админ — видят всё
        if user.role in ('teacher', 'admin'):
            return ClashJob.objects.filter(pk=job_id).exists()

        # Студент — только если есть доступ
        return ClashJobAccess.objects.filter(job_id=job_id, student=user).exists()