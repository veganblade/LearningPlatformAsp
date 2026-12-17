import pandas as pd
import os
import sys
import django
import random
import string
from datetime import datetime

# Настройка Django
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'webasp.settings')
django.setup()

from main.models import CustomUser

def generate_password():
    chars = string.ascii_letters + string.digits + '!@#$%^&*'
    return ''.join(random.choice(chars) for _ in range(10))

def main():
    print("="*60)
    print("ИМПОРТ И СОХРАНЕНИЕ ПАРОЛЕЙ")
    print("="*60)
    
    # Файл для сохранения паролей
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    password_file = f'user_passwords_{timestamp}.csv'
    
    print(f"📁 Файл для паролей: {password_file}")
    print(f"📍 Будет создан в: {os.getcwd()}")
    print("-"*60)
    
    try:
        df = pd.read_excel('users.xlsx')
        total = len(df)
        print(f"📊 Найдено пользователей в Excel: {total}")
        
        created_count = 0
        skipped_count = 0
        
        # Открываем файл ДО цикла
        with open(password_file, 'w', encoding='utf-8-sig') as f:
            # Заголовок  
            f.write("Email;Пароль;Имя;Фамилия;Отдел;Должность;Телефон\n")
            
            for i, row in df.iterrows():
                email = str(row['E-mail']).strip() if 'E-mail' in row and pd.notna(row['E-mail']) else ""
                
                if not email:
                    print(f"❌ Строка {i+1}: нет email")
                    skipped_count += 1
                    continue
                    
                if CustomUser.objects.filter(email=email).exists():
                    print(f"⚠ Строка {i+1}: {email} уже есть")
                    skipped_count += 1
                    continue
                
                password = generate_password()
                
                try:
                    user = CustomUser.objects.create_user(
                        email=email,
                        username=email,
                        password=password,
                        first_name=str(row.get('Имя', '')).strip() if pd.notna(row.get('Имя', '')) else "",
                        last_name=str(row.get('Фамилия', '')).strip() if pd.notna(row.get('Фамилия', '')) else "",
                        department=str(row.get('Подразделение', '')).strip() if pd.notna(row.get('Подразделение', '')) else "",
                        position=str(row.get('Должность', '')).strip() if pd.notna(row.get('Должность', '')) else "",
                        phone=str(row.get('Мобильный телефон', '')).strip() if pd.notna(row.get('Мобильный телефон', '')) else "",
                        is_active=True,
                    )
                    
                    print(f"✅ Строка {i+1}: {email} | Пароль: {password}")
                    
                    # Записываем в файл СРАЗУ
                    f.write(f"{email};{password};")
                    f.write(f"{user.first_name};{user.last_name};")
                    f.write(f"{user.department};{user.position};")
                    f.write(f"{user.phone}\n")
                    
                    created_count += 1
                    
                except Exception as e:
                    print(f"❌ Строка {i+1}: Ошибка {email}: {e}")
                    skipped_count += 1
        
        print("\n" + "="*60)
        print(f"📊 ИТОГ:")
        print(f"   ✅ Создано: {created_count}")
        print(f"   ⚠ Пропущено: {skipped_count}")
        print(f"   📁 Всего в Excel: {total}")
        
        if created_count > 0:
            print(f"\n💾 ФАЙЛ СОХРАНЕН: {password_file}")
            print(f"📍 Путь: {os.path.abspath(password_file)}")
            print("\n⚠ ВАЖНО:")
            print("1. Сохрани этот файл в безопасном месте")
            print("2. Раздай логины и пароли пользователям")
            print("3. Попроси сменить пароль при первом входе")
            print("4. Удали файл после раздачи")
        else:
            # Удаляем пустой файл
            if os.path.exists(password_file):
                os.remove(password_file)
            print("\n❌ Ни один пользователь не создан, файл не сохранен")
        
        print("\n🔗 Админка: http://127.0.0.1:8000/admin/main/customuser/")
        print("="*60)
        
    except FileNotFoundError:
        print(f"❌ Файл users.xlsx не найден!")
        print(f"   Положи файл в папку: {os.getcwd()}")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()