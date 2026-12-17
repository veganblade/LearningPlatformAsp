import os, sys, django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'webasp.settings')
django.setup()

from main.models import CustomUser

if not CustomUser.objects.filter(is_superuser=True).exists():
    CustomUser.objects.create_superuser(
        email='admin@test.local',
        username='admin',
        password='admin123',
        first_name='Тест',
        last_name='Админ'
    )
    print('Тестовый пользователь создан: admin / admin123')
else:
    print('Суперпользователь уже есть — пропускаю')
