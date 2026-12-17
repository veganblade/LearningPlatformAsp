import hashlib
import os
import secrets
import uuid

from django.conf import settings
from django.db import models, transaction


def source_pdf_upload_to(job, filename):
    return 'pdf_scan/%s/%s/%s' % (job.user_id, job.pk, os.path.basename(filename))


class PdfScanJob(models.Model):
    PROFILES = (
        ('bhk', 'БХК'),
        ('dgp2', 'ДГП-2'),
        ('gpng', 'Графитек'),
    )
    MODES = (
        ('docs', 'Таблицы'),
        ('iso', 'Изометрические чертежи'),
    )
    OUTPUTS = (
        ('excel_only', 'Excel'),
        ('pdf_only', 'PDF'),
        ('both', 'Excel и PDF'),
    )
    STATUSES = (
        ('queued', 'В очереди'),
        ('running', 'Обрабатывается'),
        ('done', 'Готово'),
        ('failed', 'Ошибка'),
        ('cancelled', 'Отменено'),
    )
    PROGRESS_STEPS = (
        (0, 'Создание экстрактора'),
        (10, 'БД и маски'),
        (25, 'Извлечение тегов'),
        (40, 'HARD-валидация'),
        (55, 'Excel'),
        (85, 'PDF с подсветкой'),
        (100, 'Готово'),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='pdf_scan_jobs',
        verbose_name='Пользователь',
    )
    source_pdf = models.FileField(
        upload_to=source_pdf_upload_to, blank=True, max_length=500, verbose_name='Исходный PDF',
    )
    original_filename = models.CharField(max_length=255, verbose_name='Имя файла')
    profile = models.CharField(max_length=10, choices=PROFILES, default='bhk', verbose_name='Профиль')
    processing_mode = models.CharField(max_length=10, choices=MODES, default='docs', verbose_name='Режим обработки')
    output_mode = models.CharField(max_length=20, choices=OUTPUTS, default='both', verbose_name='Результат')
    status = models.CharField(max_length=20, choices=STATUSES, default='queued', verbose_name='Статус')
    progress = models.PositiveSmallIntegerField(default=0, verbose_name='Прогресс (%)')
    log_text = models.TextField(blank=True, verbose_name='Лог')
    excel_file = models.FileField(
        upload_to=source_pdf_upload_to, blank=True, max_length=500, verbose_name='Excel',
    )
    result_pdf = models.FileField(
        upload_to=source_pdf_upload_to, blank=True, max_length=500, verbose_name='PDF с подсветкой',
    )
    error_message = models.TextField(blank=True, verbose_name='Сообщение об ошибке')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создано')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлено')
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name='Окончание')

    # --- Защита от «зависшего» обработчика ---
    # При выдаче задания (take_queued) генерируется одноразовый номер попытки.
    # Воркер обязан присылать его в progress/complete. Если задание уже отдали
    # другому процессу — старый получит ответ 409 и не затрёт чужой результат.
    claim_token = models.CharField(
        max_length=64, blank=True, default='', verbose_name='Номер текущей попытки обработки',
    )
    # Сколько раз задание автоматически вернули в очередь после таймаута
    # (команда cleanup_stale_running). После лимита — статус «ошибка».
    retry_count = models.PositiveSmallIntegerField(default=0, verbose_name='Число автоповторов')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Задание PDF SCAN'
        verbose_name_plural = 'Задания PDF SCAN'
        indexes = [
            models.Index(fields=['status', 'created_at'], name='pdfscanjob_queue'),
        ]

    def __str__(self):
        return '#%s %s' % (self.pk, self.original_filename)

    def is_finished(self):
        return self.status in ('done', 'failed', 'cancelled')

    def result_for_user(self):
        if self.error_message:
            return self.error_message
        if self.status == 'cancelled':
            return 'Отменено'
        if self.status == 'done':
            return 'Готово'
        if self.status == 'running':
            return self.progress_caption()
        return 'пока пусто'

    def can_requeue(self):
        return self.status in ('failed', 'cancelled') and bool(self.source_pdf)

    def requeue(self):
        if not self.can_requeue():
            return False
        from django.utils import timezone
        self.status = 'queued'
        self.progress = 0
        self.log_text = ''
        self.error_message = ''
        self.excel_file = ''
        self.result_pdf = ''
        self.finished_at = None
        self.claim_token = ''
        self.retry_count = 0  # ручной повтор пользователя — не автоповтор, счётчик сбрасываем
        self.created_at = timezone.now()
        self.save()
        return True

    def progress_caption(self):
        label = self.PROGRESS_STEPS[0][1]
        for mark, text in self.PROGRESS_STEPS:
            if self.progress >= mark:
                label = text
        return label

    def drop(self):
        import shutil
        from pathlib import Path
        folder = None
        if self.source_pdf:
            try:
                folder = Path(self.source_pdf.path).parent
            except (ValueError, OSError):
                folder = None
        self.delete()
        if folder and folder.is_dir():
            shutil.rmtree(folder, ignore_errors=True)

    @classmethod
    def enqueue(cls, user, pdf, profile, mode, output):
        # Сначала создаётся запись без файла. Иначе upload_to не знает PK.
        job = cls.objects.create(
            user=user,
            original_filename=os.path.basename(pdf.name),
            profile=profile,
            processing_mode=mode,
            output_mode=output,
        )
        job.source_pdf = pdf
        job.save()
        return job

    @classmethod
    def take_queued(cls, user_id):
        """Берёт следующее задание в очереди этого пользователя (личный WorkerToken)."""
        from django.db import connection

        with transaction.atomic():
            qs = cls.objects.filter(status='queued', user_id=user_id).order_by('created_at')
            if connection.features.has_select_for_update:
                lock = {}
                if connection.features.has_select_for_update_skip_locked:
                    lock['skip_locked'] = True
                qs = qs.select_for_update(**lock)
            job = qs.first()
            if not job:
                return None
            job.status = 'running'
            job.progress = 0
            job.log_text = ''
            job.error_message = ''
            job.excel_file = ''
            job.result_pdf = ''
            job.finished_at = None
            job.claim_token = uuid.uuid4().hex
            job.save()
            return job


class WorkerToken(models.Model):
    """
    Личный токен воркера ↔ пользователь. Сырой токен нигде не хранится —
    только SHA-256 хэш; сам токен показывается один раз, в момент выпуска
    (см. management command issue_worker_token).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='pdf_scan_worker_tokens',
        verbose_name='Пользователь',
    )
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    label = models.CharField(max_length=100, blank=True, verbose_name='Метка')
    revoked = models.BooleanField(default=False, verbose_name='Отозван')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Выпущен')
    last_used_at = models.DateTimeField(null=True, blank=True, verbose_name='Последнее использование')

    class Meta:
        verbose_name = 'Токен воркера'
        verbose_name_plural = 'Токены воркеров'

    def __str__(self):
        state = ' (отозван)' if self.revoked else ''
        return 'token#%s user=%s%s' % (self.pk, self.user_id, state)

    @staticmethod
    def _hash(raw_token):
        return hashlib.sha256((raw_token or '').strip().encode('utf-8')).hexdigest()

    @classmethod
    def issue(cls, user, label=''):
        raw = secrets.token_urlsafe(32)
        obj = cls.objects.create(user=user, token_hash=cls._hash(raw), label=label)
        return obj, raw

    @classmethod
    def resolve(cls, raw_token):
        if not raw_token:
            return None
        try:
            obj = cls.objects.select_related('user').get(
                token_hash=cls._hash(raw_token), revoked=False,
            )
        except cls.DoesNotExist:
            return None
        from django.utils import timezone
        cls.objects.filter(pk=obj.pk).update(last_used_at=timezone.now())
        return obj
