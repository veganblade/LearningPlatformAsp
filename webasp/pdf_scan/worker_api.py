"""
Внутренний API для обработчика PDF на отдельной ВМ.

Браузер сюда не ходит — только фоновый процесс на машине с масками тегов.

Два вида токенов:
  1) WorkerToken — личный токен пользователя. По нему воркер видит и
     забирает только очередь этого пользователя.
  2) PDF_SCAN_DISPATCHER_TOKEN — токен диспетчера, доступ только к
     queue-summary (кто сколько заданий поставил), без доступа к файлам.

Защита от «воскресшего» воркера: при выдаче задания сайт генерирует
claim_token (одноразовый номер попытки). Прогресс и завершение принимаются
только с этим номером. Если задание уже отдали другому процессу — старый
получит ответ 409 и не затрёт чужой результат.
"""
import json

from django.conf import settings
from django.http import FileResponse, Http404, JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.db.models import Count

from .models import PdfScanJob, WorkerToken


# ---------------------------------------------------------------------------
# Проверка секретного ключа в заголовке Authorization: Bearer ...
# ---------------------------------------------------------------------------

def _bearer(request):
    header = request.META.get('HTTP_AUTHORIZATION', '')
    if not header.startswith('Bearer '):
        return ''
    return header[len('Bearer '):].strip()


def _authenticate_worker(request):
    """Проверяет личный токен воркера. При успехе возвращает user_id, иначе None."""
    raw_token = _bearer(request)
    if not raw_token:
        return None
    token_obj = WorkerToken.resolve(raw_token)
    if token_obj is None:
        return None
    return token_obj.user_id


def _authenticate_dispatcher(request):
    """Ключ диспетчера — только для сводки очереди, не для обработки файлов."""
    raw_token = _bearer(request)
    expected = (getattr(settings, 'PDF_SCAN_DISPATCHER_TOKEN', '') or '').strip()
    return bool(expected) and bool(raw_token) and raw_token == expected


def _forbidden():
    return JsonResponse({'detail': 'forbidden'}, status=403)


def _load_job_for_worker(user_id, pk):
    try:
        return PdfScanJob.objects.get(pk=pk, user_id=user_id)
    except PdfScanJob.DoesNotExist:
        return None


def _check_claim_token(job, provided):
    """
    Проверка номера попытки (claim_token).
    Нужна, чтобы «зависший» воркер не затёр результат, если задание
    уже переотдали другому процессу после таймаута.
    """
    return bool(job.claim_token) and job.claim_token == (provided or '')


# ---------------------------------------------------------------------------
# Эндпоинты: забрать задание, скачать PDF, отчитаться о прогрессе и результате
# ---------------------------------------------------------------------------

def _source_url(request, job):
    path = reverse('pdf_scan:worker_source', args=[job.pk])
    query = urlencode({'ct': job.claim_token or ''})
    return request.build_absolute_uri('%s?%s' % (path, query))


def _job_payload(request, job):
    return {
        'id': job.pk,
        'original_filename': job.original_filename,
        'profile': job.profile,
        'processing_mode': job.processing_mode,
        'output_mode': job.output_mode,
        'source_download_url': _source_url(request, job),
        'claim_token': job.claim_token,
    }


@csrf_exempt
@require_POST
def claim(request):
    """Воркер забирает следующее задание из своей очереди. Пусто — ответ 204."""
    user_id = _authenticate_worker(request)
    if user_id is None:
        return _forbidden()
    job = PdfScanJob.take_queued(user_id=user_id)
    if job is None:
        return JsonResponse({}, status=204)
    return JsonResponse({'job': _job_payload(request, job)}, status=200)


@require_GET
def source(request, pk):
    """Отдаёт исходный PDF. В URL обязателен параметр ct=claim_token."""
    user_id = _authenticate_worker(request)
    if user_id is None:
        return _forbidden()
    job = _load_job_for_worker(user_id, pk)
    if job is None:
        raise Http404()
    if not job.claim_token or request.GET.get('ct') != job.claim_token:
        return _forbidden()
    if not job.source_pdf:
        raise Http404('нет исходного файла')
    return FileResponse(job.source_pdf.open('rb'))


@csrf_exempt
@require_POST
def progress(request, pk):
    """Воркер сообщает процент и дописывает строки в лог задания."""
    user_id = _authenticate_worker(request)
    if user_id is None:
        return _forbidden()
    job = _load_job_for_worker(user_id, pk)
    if job is None:
        return JsonResponse({'detail': 'not found'}, status=404)
    try:
        body = json.loads(request.body or b'{}')
    except ValueError:
        return JsonResponse({'detail': 'bad json'}, status=400)
    if not _check_claim_token(job, body.get('claim_token')):
        return JsonResponse({'detail': 'stale claim'}, status=409)
    if job.status != 'running':
        return JsonResponse({'detail': 'not running'}, status=404)

    update_fields = ['updated_at']
    if body.get('progress') is not None:
        job.progress = max(0, min(100, int(body['progress'])))
        update_fields.append('progress')
    if body.get('log_append'):
        job.log_text = (job.log_text or '') + body['log_append']
        update_fields.append('log_text')
    job.save(update_fields=update_fields)
    return JsonResponse({'status': job.status}, status=200)


@csrf_exempt
@require_POST
def complete(request, pk):
    """Воркер присылает готовые Excel/PDF или сообщение об ошибке."""
    user_id = _authenticate_worker(request)
    if user_id is None:
        return _forbidden()
    job = _load_job_for_worker(user_id, pk)
    if job is None:
        return JsonResponse({'detail': 'not found'}, status=404)
    if not _check_claim_token(job, request.POST.get('claim_token')):
        return JsonResponse({'detail': 'stale claim'}, status=409)
    if job.status != 'running':
        return JsonResponse({'detail': 'not running'}, status=404)

    status = request.POST.get('status')
    if status not in ('done', 'failed'):
        return JsonResponse({'detail': 'bad status'}, status=400)

    if request.POST.get('log_append'):
        job.log_text = (job.log_text or '') + request.POST['log_append']
    job.error_message = request.POST.get('error_message', '') or ''
    if 'excel' in request.FILES:
        job.excel_file = request.FILES['excel']
    if 'result_pdf' in request.FILES:
        job.result_pdf = request.FILES['result_pdf']
    job.status = status
    if status == 'done':
        job.progress = 100
    job.claim_token = ''
    job.finished_at = timezone.now()
    job.save()
    return JsonResponse({'status': job.status}, status=200)


@require_GET
def job_status(request, pk):
    """Проверка статуса задания (например, отмена пользователем на сайте)."""
    user_id = _authenticate_worker(request)
    if user_id is None:
        return _forbidden()
    job = _load_job_for_worker(user_id, pk)
    if job is None:
        return JsonResponse({'detail': 'not found'}, status=404)
    return JsonResponse({'status': job.status})


# ---------------------------------------------------------------------------
# Сводка очереди — единственный запрос «диспетчера» (без доступа к файлам)
# ---------------------------------------------------------------------------

@require_GET
def queue_summary(request):
    if not _authenticate_dispatcher(request):
        return _forbidden()
    rows = (
        PdfScanJob.objects.filter(status='queued')
        .values('user_id')
        .annotate(queued=Count('id'))
        .order_by('user_id')
    )
    return JsonResponse({'users': list(rows)})
