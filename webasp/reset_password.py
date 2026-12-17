# reset_passwords.py
import os
import sys
import django
import random
import string
from datetime import datetime

sys.path.append('.')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'webasp.settings')
django.setup()

from main.models import CustomUser

def generate_password():
    chars = string.ascii_letters + string.digits + '!@#$%^&*'
    return ''.join(random.choice(chars) for _ in range(10))

# Создаём файл
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
filename = f'NEW_passwords_{timestamp}.csv'

print("="*60)
print("ГЕНЕРАЦИЯ НОВЫХ ПАРОЛЕЙ ДЛЯ СУЩЕСТВУЮЩИХ ПОЛЬЗОВАТЕЛЕЙ")
print("="*60)

users = CustomUser.objects.all()
print(f"👥 Найдено пользователей в базе: {users.count()}")

with open(filename, 'w', encoding='utf-8-sig') as f:
    f.write("Email;Новый пароль;Имя;Фамилия;Отдел;Должность\n")
    
    count = 0
    for user in users:
        # Генерируем новый пароль
        new_password = generate_password()
        
        # Устанавливаем новый пароль пользователю
        user.set_password(new_password)
        user.save()
        
        # Записываем в файл
        f.write(f"{user.email};{new_password};")
        f.write(f"{user.first_name};{user.last_name};")
        f.write(f"{user.department};{user.position}\n")
        
        print(f"✅ {user.email} | Новый пароль: {new_password}")
        count += 1

print("\n" + "="*60)
print(f"💾 СОХРАНЕНО: {filename}")
print(f"📍 Путь: {os.path.abspath(filename)}")
print(f"👥 Обработано пользователей: {count}")
print("\n⚠ ВАЖНО: Раздай эти новые пароли пользователям!")
print("="*60)