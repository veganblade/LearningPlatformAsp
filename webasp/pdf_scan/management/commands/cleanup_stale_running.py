"""
Зомби-уборка: PdfScanJob.status == 'running', которые дольше
PDF_SCAN_STALE_RUNNING_MINUTES не получали progress (updated_at не двигается) —
воркер умер уже ПОСЛЕ claim, и сайт об этом не узнал бы сам.

Запускать периодически (cron / Task Scheduler / фоновый цикл в контейнере
сайта), раз в 1-5 минут.

Настройки (в settings.py сайта, с дефолтами, если не заданы):
    PDF_SCAN_STALE_RUNNING_MINUTES = 30
    PDF_SCAN_MAX_AUTO_RETRIES = 2
"""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from pdf_scan.models import PdfScanJob


class Command(BaseCommand):
    help = (
        'Переводит зависшие running-задания в queued (автоповтор) или failed '
        '(после MAX_AUTO_RETRIES). См. PDF_SCAN_ARCHITECTURE.md.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run', action='store_true',
            help='только показать, что было бы сделано, не менять БД',
        )

    def handle(self, *args, **options):
        stale_minutes = getattr(settings, 'PDF_SCAN_STALE_RUNNING_MINUTES', 30)
        max_retries = getattr(settings, 'PDF_SCAN_MAX_AUTO_RETRIES', 2)
        dry_run = options['dry_run']
        cutoff = timezone.now() - timedelta(minutes=stale_minutes)

        candidates = PdfScanJob.objects.filter(
            status='running', updated_at__lt=cutoff,
        ).values_list('pk', flat=True)

        requeued = 0
        failed = 0

        for pk in list(candidates):
            with transaction.atomic():
                # Повторная проверка под локом: могло обновиться между
                # выборкой pk-списка и этим циклом (живой воркер шлёт progress).
                job = (
                    PdfScanJob.objects.select_for_update()
                    .filter(pk=pk, status='running', updated_at__lt=cutoff)
                    .first()
                )
                if job is None:
                    continue

                if dry_run:
                    action = 'failed(no file)' if not job.source_pdf else (
                        'queued(retry %s/%s)' % (job.retry_count + 1, max_retries)
                        if job.retry_count < max_retries else 'failed(max retries)'
                    )
                    self.stdout.write('#%s would -> %s' % (job.pk, action))
                    continue

                if not job.source_pdf:
                    # Файл исчез с media — автоповтор бессмысленен, см. §3.4 "что не делать".
                    job.status = 'failed'
                    job.error_message = 'Обработка прервана, исходный файл недоступен.'
                    job.finished_at = timezone.now()
                    job.claim_token = ''
                    job.save()
                    failed += 1
                    continue

                if job.retry_count < max_retries:
                    job.status = 'queued'
                    job.progress = 0
                    job.claim_token = ''
                    job.retry_count += 1
                    job.log_text = (job.log_text or '') + (
                        '\n[авто] воркер не отвечал %s мин, возврат в очередь '
                        '(попытка %s/%s)\n' % (stale_minutes, job.retry_count, max_retries)
                    )
                    job.save()
                    requeued += 1
                else:
                    job.status = 'failed'
                    job.error_message = 'Обработка прервана, повторите вручную.'
                    job.finished_at = timezone.now()
                    job.claim_token = ''
                    job.save()
                    failed += 1

        suffix = ' (dry-run)' if dry_run else ''
        self.stdout.write(
            'stale_running: requeued=%s failed=%s cutoff_min=%s%s'
            % (requeued, failed, stale_minutes, suffix)
        )
