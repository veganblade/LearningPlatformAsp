# main/signals.py
import os
import shutil
import threading
from datetime import timedelta

from django.db.models.signals import pre_delete, pre_save, post_save
from django.dispatch import receiver
from django.conf import settings
from django.utils import timezone
from django.utils.text import slugify
from django.contrib.auth import get_user_model
from transliterate import translit

from .models import Notification, News, Course, CustomUser, KnowledgeBase

User = get_user_model()

ASYNC_DELETE_THRESHOLD = 100 * 1024 * 1024  # 100 МБ


# ==================== УТИЛИТЫ ДЛЯ УДАЛЕНИЯ ФАЙЛОВ ====================

def safe_remove(file_path, is_async=False):
    try:
        if os.path.isfile(file_path):
            if is_async:
                threading.Thread(target=os.remove, args=(file_path,), daemon=True).start()
            else:
                os.remove(file_path)
    except Exception as e:
        print(f"Ошибка удаления {file_path}: {e}")


def safe_rmtree(folder_path, is_async=False):
    try:
        if os.path.exists(folder_path):
            if is_async:
                threading.Thread(target=shutil.rmtree, args=(folder_path,), daemon=True).start()
            else:
                shutil.rmtree(folder_path)
    except Exception as e:
        print(f"Ошибка удаления папки {folder_path}: {e}")


# ==================== УДАЛЕНИЕ ФАЙЛОВ МОДЕЛЕЙ ====================

@receiver(pre_delete, sender='main.Course')
def delete_course_files(sender, instance, **kwargs):
    from .models import get_course_slug
    course_slug = get_course_slug(instance)
    course_folder = os.path.join(settings.MEDIA_ROOT, f'courses/{course_slug}')
    if os.path.exists(course_folder):
        safe_rmtree(course_folder, is_async=True)


@receiver(pre_delete, sender='main.Resource')
def delete_resource_file(sender, instance, **kwargs):
    if instance.file and os.path.isfile(instance.file.path):
        is_big = instance.file.size > ASYNC_DELETE_THRESHOLD
        safe_remove(instance.file.path, is_async=is_big)
        file_dir = os.path.dirname(instance.file.path)
        try:
            if os.path.exists(file_dir) and not os.listdir(file_dir):
                os.rmdir(file_dir)
        except Exception as e:
            print(f"Ошибка при удалении пустой папки {file_dir}: {e}")

    if instance.resource_type == 'quiz' and hasattr(instance, 'quiz') and instance.quiz:
        instance.quiz.delete()


@receiver(pre_delete, sender='main.Lesson')
def delete_lesson_files(sender, instance, **kwargs):
    from .models import get_course_slug, get_lesson_folder_name
    for field in ['video_file', 'thumbnail', 'attachments']:
        file_field = getattr(instance, field)
        if file_field and os.path.isfile(file_field.path):
            is_big = file_field.size > ASYNC_DELETE_THRESHOLD
            safe_remove(file_field.path, is_async=is_big)
    course = instance.course
    course_slug = get_course_slug(course)
    lesson_folder = get_lesson_folder_name(instance)
    lesson_path = os.path.join(settings.MEDIA_ROOT, f'courses/{course_slug}/lessons/{lesson_folder}')
    if os.path.exists(lesson_path):
        safe_rmtree(lesson_path, is_async=True)


@receiver(pre_delete, sender='main.KnowledgeBase')
def delete_knowledge_base_file(sender, instance, **kwargs):
    if instance.file and os.path.isfile(instance.file.path):
        is_big = instance.file.size > ASYNC_DELETE_THRESHOLD
        safe_remove(instance.file.path, is_async=is_big)


# ==================== СОЗДАНИЕ ПАПОК ====================

@receiver(post_save, sender='main.Lesson')
def create_lesson_folder(sender, instance, created, **kwargs):
    if created:
        from .models import get_course_slug, get_lesson_folder_name
        course = instance.course
        course_slug = get_course_slug(course)
        lesson_folder = get_lesson_folder_name(instance)
        lesson_path = os.path.join(settings.MEDIA_ROOT, f'courses/{course_slug}/lessons/{lesson_folder}')
        if not os.path.exists(lesson_path):
            os.makedirs(lesson_path, exist_ok=True)
            for subfolder in ['files', 'images', 'videos', 'thumbnails']:
                os.makedirs(os.path.join(lesson_path, subfolder), exist_ok=True)


@receiver(post_save, sender='main.KnowledgeFolder')
def create_knowledge_folder_on_disk(sender, instance, created, **kwargs):
    if created:
        parts = []
        current = instance
        while current:
            latin_name = translit(current.name, 'ru', reversed=True)
            parts.append(slugify(latin_name)[:50])
            current = current.parent
        parts.reverse()
        if instance.category:
            category_slug = instance.category.slug
            folder_path = os.path.join(settings.MEDIA_ROOT, 'knowledge_base', category_slug, *parts)
        else:
            folder_path = os.path.join(settings.MEDIA_ROOT, 'knowledge_base', *parts)
        os.makedirs(folder_path, exist_ok=True)


# ==================== УВЕДОМЛЕНИЯ: СОЗДАНИЕ ====================

@receiver(post_save, sender=News)
def notify_news_created(sender, instance, created, **kwargs):
    """При создании новости — уведомление всем активным пользователям (со звуком)."""
    if not created:
        return

    title = f'Новая новость: {instance.title[:60]}'
    plain = (instance.content or '').strip().replace('\n', ' ')
    if len(plain) > 120:
        plain = plain[:117] + '...'
    message = plain or 'Опубликована новая новость.'

    users = User.objects.filter(is_active=True).only('id')
    notifications = [
        Notification(
            user_id=u.id,
            type='global',
            category='news',
            title=title,
            message=message,
            link=f'/news/{instance.pk}/',
            is_read=False,
        )
        for u in users
    ]
    Notification.objects.bulk_create(notifications)


@receiver(post_save, sender=Course)
def notify_course_created(sender, instance, created, **kwargs):
    """При создании курса — уведомление всем активным пользователям (со звуком)."""
    if not created:
        return

    users = User.objects.filter(is_active=True).only('id')
    notifications = [
        Notification(
            user_id=u.id,
            type='global',
            category='course',
            title=f'Новый курс: {instance.title[:60]}',
            message=f'Преподаватель {instance.teacher.get_full_name_display()} создал новый курс.',
            link=f'/course/study/{instance.pk}/',
            is_read=False,
        )
        for u in users
    ]
    Notification.objects.bulk_create(notifications)


@receiver(post_save, sender=KnowledgeBase)
def notify_knowledge_created(sender, instance, created, **kwargs):
    """При создании материала — уведомление всем активным пользователям (со звуком)."""
    if not created:
        return

    title = f'Новый материал: {instance.title[:60]}'
    plain = (instance.description or '').strip().replace('\n', ' ')
    if len(plain) > 120:
        plain = plain[:117] + '...'
    if not plain:
        author_name = instance.author.get_full_name_display() if instance.author else 'Неизвестен'
        plain = f'Тип: {instance.get_file_type_display()}. Автор: {author_name}.'

    users = User.objects.filter(is_active=True).only('id')
    notifications = [
        Notification(
            user_id=u.id,
            type='global',
            category='material',
            title=title,
            message=plain,
            link=f'/knowledge/{instance.pk}/',
            is_read=False,
        )
        for u in users
    ]
    Notification.objects.bulk_create(notifications)


# ==================== УВЕДОМЛЕНИЕ ОБ ИЗМЕНЕНИИ ПРОФИЛЯ ====================

PROFILE_TRACKED_FIELDS = [
    'first_name', 'last_name', 'phone',
    'department', 'position', 'city',
    'birth_date', 'gender',
]


@receiver(pre_save, sender=CustomUser)
def store_old_profile_values(sender, instance, **kwargs):
    """Запоминаем старые значения полей профиля перед сохранением."""
    if not instance.pk:
        instance._old_profile = None
        return
    try:
        old = CustomUser.objects.get(pk=instance.pk)
        instance._old_profile = {f: getattr(old, f) for f in PROFILE_TRACKED_FIELDS}
    except CustomUser.DoesNotExist:
        instance._old_profile = None


@receiver(post_save, sender=CustomUser)
def notify_profile_update(sender, instance, created, **kwargs):
    """Уведомление о смене данных профиля — только если реально что-то изменилось."""
    if created:
        return

    old = getattr(instance, '_old_profile', None)
    if not old:
        return

    changed_fields = [f for f in PROFILE_TRACKED_FIELDS if old.get(f) != getattr(instance, f)]
    if not changed_fields:
        return

    labels = {
        'first_name': 'имя',
        'last_name': 'фамилия',
        'phone': 'телефон',
        'department': 'отдел',
        'position': 'должность',
        'city': 'город',
        'birth_date': 'дата рождения',
        'gender': 'пол',
    }
    changed_names = ', '.join(labels.get(f, f) for f in changed_fields)

    # Защита от дубликатов в течение 5 секунд
    recent_exists = Notification.objects.filter(
        user=instance,
        category='profile',
        created_at__gte=timezone.now() - timedelta(seconds=5),
    ).exists()
    if recent_exists:
        return

    Notification.objects.create(
        user=instance,
        type='local',
        category='profile',
        title='Профиль обновлён',
        message=f'Изменены данные: {changed_names}.',
        link='/profile/',
        is_read=False,
    )


# ==================== УВЕДОМЛЕНИЯ: УДАЛЕНИЕ ПРИ УДАЛЕНИИ ОБЪЕКТА ====================

@receiver(pre_delete, sender=News)
def delete_news_notifications(sender, instance, **kwargs):
    """Удаляем уведомления, связанные с удаляемой новостью."""
    Notification.objects.filter(
        category='news',
        link=f'/news/{instance.pk}/'
    ).delete()


@receiver(pre_delete, sender=Course)
def delete_course_notifications(sender, instance, **kwargs):
    """Удаляем уведомления, связанные с удаляемым курсом."""
    Notification.objects.filter(
        category='course',
        link=f'/course/study/{instance.pk}/'
    ).delete()


@receiver(pre_delete, sender=KnowledgeBase)
def delete_knowledge_notifications(sender, instance, **kwargs):
    """Удаляем уведомления, связанные с удаляемым материалом базы знаний."""
    Notification.objects.filter(
        category='material',
        link=f'/knowledge/{instance.pk}/'
    ).delete()