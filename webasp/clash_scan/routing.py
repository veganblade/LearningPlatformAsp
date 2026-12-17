from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/clash-scan/job/(?P<job_id>\d+)/$', consumers.ClashJobConsumer.as_asgi()),
]