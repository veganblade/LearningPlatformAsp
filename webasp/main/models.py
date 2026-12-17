# main/models.py
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _
import datetime
from django.utils import timezone
from django.utils.text import slugify
from django.conf import settings
from transliterate import translit
import os

# Функции для путей загрузки файлов
def get_lesson_folder_name(instance):
    latin_text = translit(instance.title, 'ru', reversed=True)
    return slugify(latin_text)[:50]

def get_course_slug(instance):
    if instance.title:
        latin_text = translit(instance.title, 'ru', reversed=True)
        return slugify(latin_text)[:50]
    return 'untitled'

def get_course_cover_path(instance, filename):
    slug = get_course_slug(instance)
    return f'courses/{slug}/cover/{filename}'

def get_course_promo_video_path(instance, filename):
    slug = get_course_slug(instance)
    return f'courses/{slug}/promo/{filename}'

def get_resource_file_path(instance, filename):
    lesson = instance.lesson
    course = lesson.course
    course_slug = get_course_slug(course)
    lesson_folder = get_lesson_folder_name(lesson)
    subfolder_map = {
        'image': 'images',
        'video': 'videos',
        'file': 'files',
    }
    subfolder = subfolder_map.get(instance.resource_type, 'files')
    return f'courses/{course_slug}/lessons/{lesson_folder}/{subfolder}/{filename}'

def get_lesson_video_path(instance, filename):
    course = instance.course
    course_slug = get_course_slug(course)
    lesson_folder = get_lesson_folder_name(instance)
    return f'courses/{course_slug}/lessons/{lesson_folder}/videos/{filename}'

def get_lesson_thumbnail_path(instance, filename):
    course = instance.course
    course_slug = get_course_slug(course)
    lesson_folder = get_lesson_folder_name(instance)
    return f'courses/{course_slug}/lessons/{lesson_folder}/thumbnails/{filename}'

def get_lesson_attachment_path(instance, filename):
    course = instance.course
    course_slug = get_course_slug(course)
    return f'courses/{course_slug}/attachments/{filename}'

# Функции для базы знаний
def get_knowledge_folder_full_path(folder):
    """
    Рекурсивно собирает относительный путь к папке (без knowledge_base).
    Пример: если folder = Папка1/Папка2, возвращает 'папка1/папка2'
    """
    parts = []
    current = folder
    while current:
        latin_name = translit(current.name, 'ru', reversed=True)
        parts.append(slugify(latin_name)[:50])
        current = current.parent
    parts.reverse()
    return os.path.join(*parts)   # убрали 'knowledge_base'

def get_knowledge_base_file_path(instance, filename):
    """
    Сохраняет файл в папку: knowledge_base/категория/путь_папки/файл
    Если категория не указана – knowledge_base/путь_папки/файл
    """
    folder_path = ''
    if instance.folder:
        folder_path = get_knowledge_folder_full_path(instance.folder)  # теперь без 'knowledge_base'

    if instance.category:
        category_slug = instance.category.slug
        if folder_path:
            return os.path.join('knowledge_base', category_slug, folder_path, filename)
        else:
            return os.path.join('knowledge_base', category_slug, filename)
    else:
        if folder_path:
            return os.path.join('knowledge_base', folder_path, filename)
        else:
            return os.path.join('knowledge_base', filename)

# ИКОНКИ ДЛЯ КНОПОК
class CourseIcon(models.Model):
    ICON_CHOICES = [
        ('📚', '📚 Книги'),
        ('🎮', '🎮 Игры/Unity'),
        ('🏗️', '🏗️ Строительство'),
        ('📐', '📐 Черчение'),
        ('🔧', '🔧 Инструменты'),
        ('✏️', '✏️ Рисование'),
        ('🏠', '🏠 Архитектура'),
        ('📊', '📊 Аналитика'),
        ('🔩', '🔩 Механика'),
        ('📱', '📱 Технологии'),
        ('⚡', '⚡ Электричество'),
        ('💧', '💧 Вода'),
        ('🌡️', '🌡️ Климат'),
        ('🏭', '🏭 Промышленность'),
        ('🎨', '🎨 Дизайн'),
        ('🤖', '🤖 Роботы'),
        ('💻', '💻 Программирование'),
        ('📈', '📈 Бизнес'),
        ('🔬', '🔬 Наука'),
        ('🚀', '🚀 Инновации'),
    ]
    
    icon = models.CharField('Иконка', max_length=10, choices=ICON_CHOICES, unique=True)
    name = models.CharField('Название иконки', max_length=50)
    description = models.CharField('Описание', max_length=200, blank=True)
    
    class Meta:
        verbose_name = 'Иконка курса'
        verbose_name_plural = 'Иконки курсов'
    
    def __str__(self):
        return f"{self.icon} {self.name}"

# ПОЛЬЗОВАТЕЛИ
class CustomUser(AbstractUser):
    USER_ROLE_CHOICES = [
        ('student', 'Студент'),
        ('teacher', 'Преподаватель'),
        ('admin', 'Администратор'),
    ]
    
    email = models.EmailField(_('email address'), unique=True)
    department = models.CharField(_('department'), max_length=100, blank=True)
    position = models.CharField(_('position'), max_length=100, blank=True)
    phone = models.CharField(_('phone'), max_length=20, blank=True)
    role = models.CharField(_('role'), max_length=10, choices=USER_ROLE_CHOICES, default='student')
    teacher = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='students', limit_choices_to={'role': 'teacher'})
    photo = models.ImageField('Фото профиля', upload_to='avatars/', blank=True, null=True)

    # === НОВЫЕ ПОЛЯ ===
    city = models.CharField('Город', max_length=100, blank=True)
    birth_date = models.DateField('Дата рождения', null=True, blank=True)
    GENDER_CHOICES = [
        ('male', 'Мужской'),
        ('female', 'Женский'),
        ('other', 'Другой'),
        ('not_specified', 'Не указан'),
    ]
    gender = models.CharField('Пол', max_length=20, choices=GENDER_CHOICES, default='not_specified', blank=True)

    last_activity = models.DateTimeField('Последняя активность', null=True, blank=True)

    def is_online(self):
        if not self.last_activity:
            return False
        from django.utils import timezone
        delta = timezone.now() - self.last_activity
        return delta.total_seconds() < 300  # 5 минут

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    class Meta:
        verbose_name = _('user')
        verbose_name_plural = _('users')
        ordering = ['-date_joined']

    def __str__(self):
        return f"{self.email} ({self.get_role_display()})"

    def get_full_name_display(self):
        if self.last_name and self.first_name:
            return f"{self.last_name} {self.first_name}"
        return self.username

    def get_initials(self):
        initials = ''
        if self.last_name:
            initials += self.last_name[0].upper()
        if self.first_name:
            initials += self.first_name[0].upper()
        return initials if initials else self.username[:2].upper()

    def get_phone_display(self):
        return self.phone if self.phone else 'Телефон не указан'

    def get_department_display(self):
        return self.department if self.department else 'Отдел не указан'

    def get_position_display(self):
        return self.position if self.position else 'Должность не указана'

    def is_admin(self):
        return self.role == 'admin'

    def is_teacher(self):
        return self.role == 'teacher'

    def is_student(self):
        return self.role == 'student'

    def get_teachers(self):
        if self.is_admin():
            return CustomUser.objects.filter(role='teacher')
        return CustomUser.objects.none()

    def get_my_students(self):
        if self.is_teacher():
            return self.students.all()
        return CustomUser.objects.none()

# КУРСЫ
class Course(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Черновик'),
        ('active', 'Активный'),
        ('archived', 'Архивный'),
    ]
    LEVEL_CHOICES = [
        ('beginner', 'Начальный'),
        ('intermediate', 'Средний'),
        ('advanced', 'Продвинутый'),
    ]
    
    title = models.CharField('Название курса', max_length=200)
    slug = models.SlugField('URL', unique=True, blank=True)
    description = models.TextField('Описание')
    short_description = models.CharField('Краткое описание', max_length=300, blank=True)
    cover_image = models.ImageField('Обложка', upload_to=get_course_cover_path, blank=True, null=True)
    promo_video = models.FileField('Промо-видео', upload_to=get_course_promo_video_path, blank=True, null=True)
    promo_video_url = models.URLField('URL промо-видео', blank=True)
    category = models.CharField('Категория', max_length=100, default='Общее')
    tags = models.CharField('Теги', max_length=300, blank=True, help_text='Через запятую')
    level = models.CharField('Уровень', max_length=20, choices=LEVEL_CHOICES, default='beginner')
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default='draft')
    icon = models.ForeignKey(CourseIcon, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Иконка курса')
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлен', auto_now=True)
    published_at = models.DateTimeField('Опубликован', null=True, blank=True)
    teacher = models.ForeignKey('CustomUser', on_delete=models.CASCADE, related_name='courses',
                                verbose_name='Преподаватель', limit_choices_to={'role': 'teacher'})
    students = models.ManyToManyField('CustomUser', related_name='enrolled_courses', verbose_name='Студенты',
                                      blank=True, through='Enrollment')
    
    class Meta:
        verbose_name = 'Курс'
        verbose_name_plural = 'Курсы'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while Course.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        if not self.slug:
            import uuid
            self.slug = str(uuid.uuid4())[:8]
        if not self.pk:
            super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)
    
    def get_students_count(self):
        return self.enrollments.filter(is_active=True).count()
    
    def get_course_materials(self):
        return self.course_materials.select_related('material').all().order_by('order')
    
    def add_material(self, material, order=0, is_required=True, description=''):
        return CourseMaterial.objects.create(course=self, material=material, order=order,
                                             is_required=is_required, description=description)
    
    def remove_material(self, material):
        self.course_materials.filter(material=material).delete()

# УРОКИ
class Lesson(models.Model):
    LESSON_TYPE_CHOICES = [
        ('video', 'Видеоурок'),
        ('article', 'Статья'),
        ('quiz', 'Тест'),
        ('assignment', 'Задание'),
    ]
    
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='lessons', verbose_name='Курс')
    title = models.CharField('Название урока', max_length=200)
    lesson_type = models.CharField('Тип урока', max_length=20, choices=LESSON_TYPE_CHOICES, default='video')
    description = models.TextField('Описание', blank=True)
    content = models.TextField('Контент (HTML/Markdown)', blank=True)
    video_url = models.URLField('URL видео', blank=True)
    video_file = models.FileField('Видеофайл', upload_to=get_lesson_video_path, blank=True, null=True, max_length=500)
    duration = models.DurationField('Длительность', blank=True, null=True)
    thumbnail = models.ImageField('Превью', upload_to=get_lesson_thumbnail_path, blank=True, null=True, max_length=500)
    attachments = models.FileField('Прикрепленный файл', upload_to=get_lesson_attachment_path, blank=True, null=True, max_length=500)
    views = models.PositiveIntegerField('Просмотры', default=0)
    tags = models.CharField('Теги', max_length=300, blank=True)
    order = models.PositiveIntegerField('Порядок', default=0)
    is_free = models.BooleanField('Бесплатный', default=False)
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    
    class Meta:
        ordering = ['order']
        verbose_name = 'Урок'
        verbose_name_plural = 'Уроки'
    
    def __str__(self):
        return f"{self.course.title} - {self.title}"
    
    def get_lesson_materials(self):
        return self.lesson_materials.select_related('material').all().order_by('order')
    
    def add_material(self, material, order=0):
        return LessonMaterial.objects.create(lesson=self, material=material, order=order)
    
    def remove_material(self, material):
        self.lesson_materials.filter(material=material).delete()

# ТЕСТЫ (Quiz)
GRADE_SCALE = [
    (51, 60, '3', 'Удовлетворительно'),
    (61, 68, '4', 'Хорошо'),
    (69, 85, '4', 'Очень хорошо'),
    (86, 94, '5', 'Отлично'),
    (95, 100, '5', 'Превосходно'),
]

class Quiz(models.Model):
    lesson = models.OneToOneField(Lesson, on_delete=models.CASCADE, related_name='quiz', verbose_name='Урок')
    description = models.TextField('Описание теста', blank=True)
    pass_percent = models.PositiveIntegerField('Проходной процент', default=70)
    
    class Meta:
        verbose_name = 'Тест'
        verbose_name_plural = 'Тесты'
    
    def __str__(self):
        return f'Тест: {self.lesson.title}'
    
    @staticmethod
    def get_grade(percent):
        if percent < 51:
            return None, None
        for min_p, max_p, num, desc in GRADE_SCALE:
            if min_p <= percent <= max_p:
                return num, desc
        return None, None

class Question(models.Model):
    QUESTION_TYPE_CHOICES = [
        ('single', 'Одиночный выбор'),
        ('multiple', 'Множественный выбор'),
        ('text', 'Текстовый ответ'),
    ]
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='questions', verbose_name='Тест')
    text = models.TextField('Текст вопроса')
    question_type = models.CharField('Тип вопроса', max_length=10, choices=QUESTION_TYPE_CHOICES, default='single')
    order = models.PositiveIntegerField('Порядок', default=0)
    image = models.ImageField('Изображение к вопросу', upload_to='quiz_images/', blank=True, null=True)
    
    class Meta:
        ordering = ['order']
        verbose_name = 'Вопрос'
        verbose_name_plural = 'Вопросы'
    
    def __str__(self):
        return f'Вопрос #{self.order}: {self.text[:50]}'

class Option(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='options', verbose_name='Вопрос')
    text = models.CharField('Текст ответа', max_length=300)
    is_correct = models.BooleanField('Правильный', default=False)
    
    class Meta:
        verbose_name = 'Вариант ответа'
        verbose_name_plural = 'Варианты ответов'
    
    def __str__(self):
        return f'{self.text} {"✓" if self.is_correct else ""}'

class QuizAttempt(models.Model):
    student = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='quiz_attempts', verbose_name='Студент')
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='attempts', verbose_name='Тест')
    score = models.PositiveIntegerField('Баллы', default=0)
    total = models.PositiveIntegerField('Всего вопросов', default=0)
    percent = models.PositiveIntegerField('Процент', default=0)
    passed = models.BooleanField('Пройден', default=False)
    grade = models.CharField('Оценка', max_length=50, blank=True, null=True)
    started_at = models.DateTimeField('Начат', auto_now_add=True)
    completed_at = models.DateTimeField('Завершён', null=True, blank=True)
    
    class Meta:
        verbose_name = 'Попытка теста'
        verbose_name_plural = 'Попытки тестов'
        ordering = ['-started_at']
    
    def __str__(self):
        return f'{self.student.email} - {self.quiz.lesson.title} ({self.percent}%)'

# ДОП МАТЕРИАЛЫ К УРОКУ
class Resource(models.Model):
    RESOURCE_TYPE_CHOICES = [
        ('file', '📁 Файл'),
        ('image', '🖼️ Изображение'),
        ('link', '🔗 Ссылка'),
        ('video', '🎬 Видео'),
        ('quiz', '📋 Тест'),
    ]
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='resources', verbose_name='Урок')
    title = models.CharField('Название материала', max_length=200)
    resource_type = models.CharField('Тип материала', max_length=20, choices=RESOURCE_TYPE_CHOICES, default='file')
    file = models.FileField('Файл', upload_to=get_resource_file_path, blank=True, null=True, max_length=500)
    url = models.URLField('URL', blank=True, null=True)
    quiz = models.OneToOneField(Quiz, on_delete=models.SET_NULL, null=True, blank=True, related_name='resource', verbose_name='Связанный тест')
    order = models.PositiveIntegerField('Порядок', default=0)
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    
    class Meta:
        verbose_name = 'Материал урока'
        verbose_name_plural = 'Материалы уроков'
        ordering = ['order', 'created_at']
    
    def __str__(self):
        return self.title
    
    def get_icon(self):
        icons = {'file': '📁', 'image': '🖼️', 'link': '🔗', 'video': '🎬', 'quiz': '📋'}
        return icons.get(self.resource_type, '📄')
    
    def get_type_display_ru(self):
        displays = {'file': 'Файл', 'image': 'Изображение', 'link': 'Ссылка', 'video': 'Видео', 'quiz': 'Тест'}
        return displays.get(self.resource_type, 'Другое')

# ЗАПИСЬ НА КУРС
class Enrollment(models.Model):
    student = models.ForeignKey('CustomUser', on_delete=models.CASCADE, related_name='enrollments')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='enrollments')
    enrolled_at = models.DateTimeField('Записался', auto_now_add=True)
    is_active = models.BooleanField('Активна', default=True)
    completed = models.BooleanField('Завершен', default=False)
    completed_at = models.DateTimeField('Завершен', null=True, blank=True)
    
    class Meta:
        verbose_name = 'Запись на курс'
        verbose_name_plural = 'Записи на курсы'
        unique_together = ['student', 'course']
    
    def __str__(self):
        return f"{self.student.email} → {self.course.title}"

# ПРОГРЕСС СТУДЕНТА
class StudentProgress(models.Model):
    student = models.ForeignKey('CustomUser', on_delete=models.CASCADE, related_name='progress')
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='progress')
    is_completed = models.BooleanField('Завершено', default=False)
    completed_at = models.DateTimeField('Завершено в', null=True, blank=True)
    watch_time = models.DurationField('Время просмотра', default=datetime.timedelta(0))
    last_watched = models.DateTimeField('Последний просмотр', auto_now=True)
    
    class Meta:
        unique_together = ['student', 'lesson']
        verbose_name = 'Прогресс студента'
        verbose_name_plural = 'Прогресс студентов'
    
    def __str__(self):
        return f"{self.student.email} - {self.lesson.title}"

# БАЗА ЗНАНИЙ
class Category(models.Model):
    name = models.CharField('Название категории', max_length=100, unique=True)
    slug = models.SlugField('URL', max_length=100, unique=True, blank=True)
    icon = models.CharField('Иконка (эмодзи)', max_length=10, blank=True, default='📁')

    class Meta:
        verbose_name = 'Категория базы знаний'
        verbose_name_plural = 'Категории базы знаний'
        ordering = ['name']

    def __str__(self):
        return f"{self.icon} {self.name}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

class KnowledgeFolder(models.Model):
    name = models.CharField('Название папки', max_length=100)
    description = models.TextField('Описание', blank=True)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='subfolders', verbose_name='Родительская папка')
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,   # или CASCADE, но с SET_NULL безопаснее
        null=True,
        blank=True,
        verbose_name='Категория',
        related_name='folders'
    )

    class Meta:
        verbose_name = 'Папка базы знаний'
        verbose_name_plural = 'Папки базы знаний'
        ordering = ['name']

    def __str__(self):
        return f"{self.category.name} / {self.name}" if self.category else self.name

class KnowledgeBase(models.Model):
    FILE_TYPE_CHOICES = [
        ('pdf', 'PDF документ'),
        ('doc', 'Word документ'),
        ('docx', 'Word документ (новый)'),
        ('xls', 'Excel таблица'),
        ('xlsx', 'Excel таблица (новая)'),
        ('ppt', 'Презентация'),
        ('pptx', 'Презентация (новая)'),
        ('video', 'Видео'),
        ('image', 'Изображение'),
        ('archive', 'Архив'),
        ('other', 'Другое'),
    ]
    
    title = models.CharField('Название', max_length=200)
    description = models.TextField('Описание', blank=True)
    file = models.FileField('Файл', upload_to=get_knowledge_base_file_path, max_length=500)
    file_type = models.CharField('Тип файла', max_length=10, choices=FILE_TYPE_CHOICES)
    file_size = models.BigIntegerField('Размер файла (байт)', default=0)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Категория', related_name='knowledge_items')
    tags = models.CharField('Теги', max_length=300, blank=True, help_text='Через запятую')
    department = models.CharField('Отдел', max_length=100, blank=True)
    folder = models.ForeignKey(KnowledgeFolder, on_delete=models.SET_NULL, null=True, blank=True, related_name='items', verbose_name='Папка')
    is_public = models.BooleanField('Общий доступ', default=True)
    author = models.ForeignKey('CustomUser', on_delete=models.SET_NULL, null=True, related_name='knowledge_base_items', verbose_name='Автор')
    downloads = models.PositiveIntegerField('Скачивания', default=0)
    views = models.PositiveIntegerField('Просмотры', default=0)
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлен', auto_now=True)
    
    class Meta:
        verbose_name = 'Материал базы знаний'
        verbose_name_plural = 'База знаний'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        if self.file and not self.file_type:
            ext = self.file.name.split('.')[-1].lower()
            file_type_map = {
                'pdf': 'pdf', 'doc': 'doc', 'docx': 'docx', 'xls': 'xls', 'xlsx': 'xlsx',
                'ppt': 'ppt', 'pptx': 'pptx', 'mp4': 'video', 'avi': 'video', 'mov': 'video',
                'jpg': 'image', 'jpeg': 'image', 'png': 'image', 'gif': 'image',
                'zip': 'archive', 'rar': 'archive', '7z': 'archive',
            }
            self.file_type = file_type_map.get(ext, 'other')
        if self.file:
            self.file_size = self.file.size
        super().save(*args, **kwargs)
    
    def get_usage_info(self):
        course_usage = self.course_usage.select_related('course').all()
        lesson_usage = self.lesson_usage.select_related('lesson__course').all()
        return {'courses': course_usage, 'lessons': lesson_usage}
    
    def is_used_in_course(self, course):
        return self.course_usage.filter(course=course).exists()
    
    def is_used_in_lesson(self, lesson):
        return self.lesson_usage.filter(lesson=lesson).exists()
    
    def get_courses_using_material(self):
        return Course.objects.filter(course_materials__material=self).distinct()
    
    def get_lessons_using_material(self):
        return Lesson.objects.filter(lesson_materials__material=self).distinct()

# Связующие модели
class CourseMaterial(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='course_materials', verbose_name='Курс')
    material = models.ForeignKey(KnowledgeBase, on_delete=models.CASCADE, related_name='course_usage', verbose_name='Материал')
    order = models.PositiveIntegerField('Порядок', default=0)
    is_required = models.BooleanField('Обязательный', default=True)
    description = models.TextField('Описание для курса', blank=True)
    
    class Meta:
        ordering = ['order']
        verbose_name = 'Материал курса'
        verbose_name_plural = 'Материалы курсов'
        unique_together = ['course', 'material']
    
    def __str__(self):
        return f"{self.course.title} - {self.material.title}"

class LessonMaterial(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='lesson_materials', verbose_name='Урок')
    material = models.ForeignKey(KnowledgeBase, on_delete=models.CASCADE, related_name='lesson_usage', verbose_name='Материал')
    order = models.PositiveIntegerField('Порядок', default=0)
    
    class Meta:
        ordering = ['order']
        verbose_name = 'Материал урока'
        verbose_name_plural = 'Материалы уроков'
        unique_together = ['lesson', 'material']
    
    def __str__(self):
        return f"{self.lesson.title} - {self.material.title}"

# Статистика
class CourseCompletion(models.Model):
    student = models.ForeignKey('CustomUser', on_delete=models.CASCADE, related_name='course_completions')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='completions')
    completed_at = models.DateTimeField('Дата завершения', auto_now_add=True)
    days_spent = models.PositiveIntegerField('Дней потрачено', default=0)
    videos_watched = models.PositiveIntegerField('Видео просмотрено', default=0)
    materials_downloaded = models.PositiveIntegerField('Материалов скачано', default=0)
    total_lessons = models.PositiveIntegerField('Всего уроков', default=0)
    statistics = models.JSONField('Детальная статистика', default=dict, blank=True)
    
    class Meta:
        verbose_name = 'Завершенный курс'
        verbose_name_plural = 'Завершенные курсы'
        unique_together = ['student', 'course']
    
    def __str__(self):
        return f"{self.student.email} завершил {self.course.title}"

class MaterialDownload(models.Model):
    student = models.ForeignKey('CustomUser', on_delete=models.CASCADE, related_name='material_downloads')
    material = models.ForeignKey(KnowledgeBase, on_delete=models.CASCADE, related_name='download_records')
    downloaded_at = models.DateTimeField('Время скачивания', auto_now_add=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True, related_name='material_downloads')
    
    class Meta:
        verbose_name = 'Скачивание материала'
        verbose_name_plural = 'Скачивания материалов'
        ordering = ['-downloaded_at']
    
    def __str__(self):
        return f"{self.student.email} скачал {self.material.title}"


class News(models.Model):
    title = models.CharField('Заголовок', max_length=200)
    content = models.TextField('Содержание')
    image = models.ImageField('Изображение', upload_to='news/', blank=True, null=True)
    author = models.ForeignKey('CustomUser', on_delete=models.CASCADE, related_name='news_author', verbose_name='Автор')
    created_at = models.DateTimeField('Создано', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлено', auto_now=True)
    is_pinned = models.BooleanField('Закреплено', default=False)

    class Meta:
        verbose_name = 'Новость'
        verbose_name_plural = 'Новости'
        ordering = ['-is_pinned', '-created_at']

    def __str__(self):
        return self.title

    def get_comments_count(self):
        return self.comments.count()

    def get_reactions_count(self):
        reactions = self.reactions.values('reaction_type').annotate(total=models.Count('reaction_type'))
        return {item['reaction_type']: item['total'] for item in reactions}

    def get_user_reaction(self, user):
        if user.is_authenticated:
            reaction = self.reactions.filter(user=user).first()
            return reaction.reaction_type if reaction else None
        return None


REACTION_CHOICES = [
    ('like', '❤️'), 
    ('fire', '🔥'), 
    ('party', '🎉'), 
    ('clap', '👏'),
    ('star', '🤩'), 
    ('heart_eyes', '😍'), 
    ('thumbs_up', '👍'), 
    ('thumbs_down', '👎'),
]

class NewsReaction(models.Model):
    news = models.ForeignKey(News, on_delete=models.CASCADE, related_name='reactions', verbose_name='Новость')
    user = models.ForeignKey('CustomUser', on_delete=models.CASCADE, related_name='news_reactions', verbose_name='Пользователь')
    reaction_type = models.CharField('Тип реакции', max_length=20, choices=REACTION_CHOICES)
    created_at = models.DateTimeField('Создано', auto_now_add=True)

    class Meta:
        unique_together = ['news', 'user']
        verbose_name = 'Реакция на новость'
        verbose_name_plural = 'Реакции на новости'

    def __str__(self):
        return f'{self.user.email} reacted {self.reaction_type} to {self.news.title[:20]}'


class NewsComment(models.Model):
    news = models.ForeignKey(News, on_delete=models.CASCADE, related_name='comments', verbose_name='Новость')
    user = models.ForeignKey('CustomUser', on_delete=models.CASCADE, related_name='news_comments', verbose_name='Пользователь')
    text = models.TextField('Текст комментария')
    created_at = models.DateTimeField('Создано', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлено', auto_now=True)

    class Meta:
        verbose_name = 'Комментарий к новости'
        verbose_name_plural = 'Комментарии к новостям'
        ordering = ['created_at']

    def __str__(self):
        return f'{self.user.email} - {self.news.title[:20]}'


class FAQ(models.Model):
    question = models.CharField('Вопрос', max_length=255)
    answer = models.TextField('Ответ')
    order = models.PositiveIntegerField('Порядок', default=0)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField('Создан', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлён', auto_now=True)

    class Meta:
        verbose_name = 'Часто задаваемый вопрос'
        verbose_name_plural = 'Часто задаваемые вопросы'
        ordering = ['order', 'created_at']

    def __str__(self):
        return self.question


class Notification(models.Model):
    TYPE_CHOICES = [
        ('global', 'Общее'),
        ('local', 'Личное'),
    ]
    CATEGORY_CHOICES = [
        ('news', 'Новости'),
        ('course', 'Курс'),
        ('profile', 'Профиль'),
        ('material', 'Материал'),
        ('system', 'Системное'),
        ('quiz', 'Тест'),
    ]
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='global')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='system')
    title = models.CharField(max_length=255)
    message = models.TextField()
    link = models.URLField(blank=True, null=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Уведомление'
        verbose_name_plural = 'Уведомления'