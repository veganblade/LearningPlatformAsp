from django.db import models
from django.conf import settings


class ClashJob(models.Model):
    STATUS_CHOICES = [
        ('queued', 'В очереди'),
        ('parsing', 'Обработка'),
        ('done', 'Готово'),
        ('failed', 'Ошибка'),
    ]
    FILE_TYPE_CHOICES = [
        ('html', 'HTML'),
        ('xml', 'XML'),
        ('zip', 'ZIP'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='clash_jobs', verbose_name='Загрузил'
    )
    file = models.FileField('Файл отчёта', upload_to='clash_scan/%Y/%m/%d/')
    original_filename = models.CharField('Имя файла', max_length=255, blank=True)
    file_type = models.CharField('Тип', max_length=10, choices=FILE_TYPE_CHOICES, default='html')
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default='queued')
    progress = models.PositiveIntegerField('Прогресс, %', default=0)
    error_message = models.TextField('Ошибка', blank=True)
    total_clashes = models.PositiveIntegerField('Всего коллизий', default=0)
    total_tests = models.PositiveIntegerField('Всего тестов', default=0)
    created_at = models.DateTimeField('Создано', auto_now_add=True)
    parsed_at = models.DateTimeField('Обработано', null=True, blank=True)

    # Доступ для студентов
    assigned_students = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through='ClashJobAccess',
        through_fields=('job', 'student'),   # ← вот это добавь
        related_name='assigned_clash_jobs',
        blank=True,
        verbose_name='Доступен студентам'
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Задание ClashScan'
        verbose_name_plural = 'Задания ClashScan'

    def __str__(self):
        return f'#{self.pk} — {self.original_filename}'


class ClashJobAccess(models.Model):
    """Кто из студентов имеет доступ к отчёту."""
    job = models.ForeignKey(ClashJob, on_delete=models.CASCADE, related_name='access_list')
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='clash_job_access', limit_choices_to={'role': 'student'},
        verbose_name='Студент'
    )
    added_at = models.DateTimeField('Добавлен', auto_now_add=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name='clash_job_access_added'
    )

    class Meta:
        unique_together = ['job', 'student']
        verbose_name = 'Доступ к отчёту'
        verbose_name_plural = 'Доступы к отчётам'

    def __str__(self):
        return f'{self.student.email} → #{self.job.pk}'


class ClashTest(models.Model):
    # без изменений
    job = models.ForeignKey(ClashJob, on_delete=models.CASCADE, related_name='tests')
    name = models.CharField('Название теста', max_length=500)
    order = models.PositiveIntegerField('Порядок', default=0)
    total = models.PositiveIntegerField('Коллизий', default=0)

    class Meta:
        ordering = ['order', 'id']
        verbose_name = 'Тест ClashScan'
        verbose_name_plural = 'Тесты ClashScan'

    def __str__(self):
        return self.name


class ClashResult(models.Model):
    WORK_STATUS_CHOICES = [
        ('open', 'Открыта'),
        ('in_progress', 'В работе'),
        ('done', 'Устранена'),
        ('rejected', 'Отклонена'),
        ('verified', 'Проверено'),
    ]

    test = models.ForeignKey(ClashTest, on_delete=models.CASCADE, related_name='clashes')
    item1 = models.TextField('Элемент 1', blank=True)
    item2 = models.TextField('Элемент 2', blank=True)
    item1_path = models.TextField('Путь элемента 1', blank=True)
    item2_path = models.TextField('Путь элемента 2', blank=True)
    status = models.CharField('Статус Navisworks', max_length=50, blank=True)
    distance = models.CharField('Расстояние', max_length=50, blank=True)
    grid_location = models.CharField('Сетка', max_length=100, blank=True)
    clash_point = models.CharField('Точка конфликта', max_length=200, blank=True)
    guid1 = models.CharField('GUID 1', max_length=100, blank=True)
    guid2 = models.CharField('GUID 2', max_length=100, blank=True)
    switchback_url = models.CharField('SwitchBack URL', max_length=500, blank=True)
    image = models.CharField('Превью', max_length=255, blank=True)
    order = models.PositiveIntegerField('Порядок', default=0)

    # GRS-свойства
    grs_bore1 = models.CharField('GRS_BORE (item1)', max_length=200, blank=True)
    grs_desc1 = models.CharField('GRS_DESC (item1)', max_length=500, blank=True)
    grs_sequ1 = models.CharField('GRS_SEQU (item1)', max_length=200, blank=True)
    grs_bore2 = models.CharField('GRS_BORE (item2)', max_length=200, blank=True)
    grs_desc2 = models.CharField('GRS_DESC (item2)', max_length=500, blank=True)
    grs_sequ2 = models.CharField('GRS_SEQU (item2)', max_length=200, blank=True)

    # === РАБОЧИЙ ПРОЦЕСС ===
    work_status = models.CharField(
        'Рабочий статус', max_length=20,
        choices=WORK_STATUS_CHOICES, default='open'
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='assigned_clashes',
        verbose_name='Исполнитель'
    )
    comment = models.TextField('Комментарий', blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='updated_clashes',
        verbose_name='Изменил'
    )
    updated_at = models.DateTimeField('Обновлено', auto_now=True)

    class Meta:
        ordering = ['order', 'id']
        verbose_name = 'Коллизия'
        verbose_name_plural = 'Коллизии'
        indexes = [
            models.Index(fields=['work_status']),
            models.Index(fields=['assigned_to']),
            models.Index(fields=['updated_at']),
        ]

    def __str__(self):
        return f'{self.item1[:30]} ↔ {self.item2[:30]}'

    @property
    def image_url(self):
        if not self.image:
            return ''
        return f'{settings.MEDIA_URL}clash_scan/{self.test.job_id}/images/{self.image}'


class ClashFilterRule(models.Model):
    # без изменений
    CONDITION_CHOICES = [
        ('always', 'Всегда (без учёта расстояния)'),
        ('distance_lte', 'Расстояние ≤ X мм (по модулю)'),
        ('distance_gt', 'Расстояние > X мм (по модулю)'),
    ]
    ACTION_CHOICES = [
        ('hide', 'Скрыть'),
        ('show', 'Оставить (перебить другие правила)'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='clash_rules', verbose_name='Пользователь'
    )
    name = models.CharField('Название', max_length=150)
    disc1_contains = models.CharField('Элемент 1 содержит', max_length=100, blank=True)
    disc2_contains = models.CharField('Элемент 2 содержит', max_length=100, blank=True)
    condition = models.CharField('Условие', max_length=20, choices=CONDITION_CHOICES, default='always')
    tolerance_mm = models.IntegerField('Допуск, мм', null=True, blank=True)
    action = models.CharField('Действие', max_length=10, choices=ACTION_CHOICES, default='hide')
    priority = models.PositiveSmallIntegerField('Приоритет (1/2/3)', default=2)
    is_active = models.BooleanField('Активно', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Правило ClashScan'
        verbose_name_plural = 'Правила ClashScan'

    def __str__(self):
        return f'{self.name} ({self.get_action_display()})'


class ClashStatusLog(models.Model):
    """История изменений статусов (для аудита)."""
    clash = models.ForeignKey(ClashResult, on_delete=models.CASCADE, related_name='status_log')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'История статуса'
        verbose_name_plural = 'История статусов'