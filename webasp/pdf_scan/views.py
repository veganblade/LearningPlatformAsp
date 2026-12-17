import io
import json
import os
import re
import zipfile
from typing import BinaryIO, Iterable, List, Optional, Union

import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.core.files import File
from django.http import FileResponse, Http404, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .access import private_tag_check_allowed
from .forms import PdfScanUploadForm
from .models import PdfScanJob
from .tag_check import (
    TagCheckError, check_many, class_library_from_settings, compare_class_and_element_type,
    drop_result, excel_file, export_private_tag_check,
    load_result, save_result, tags_from_3d_csv, tags_from_private_csv,
    tags_from_upload, _PRIVATE_MAX_TAGS,
)

_ExcelSource = Union[BinaryIO, bytes]

_TAGS_SHEET = 'Tags'
_TAGS_HEADERS = [
    'filename', 'tag_value', 'page_number', 'mask_id', 'mask_code',
    'validation_status', 'errors', 'revision_number', 'merged_from_lines',
    'found_in_engineering',
]


def _open_excel_workbook(source: _ExcelSource):
    # Без read_only: иначе openpyxl иногда не видит строки и сводка получается пустой.
    if isinstance(source, bytes):
        return openpyxl.load_workbook(io.BytesIO(source), data_only=False)
    source.seek(0)
    return openpyxl.load_workbook(source, data_only=False)


def _autosize_sheet_columns(ws):
    for column in ws.columns:
        first = column[0] if column else None
        if not first or not hasattr(first, 'column_letter'):
            continue
        letter = getattr(first, 'column_letter', None)
        if not letter:
            continue
        width = 0
        for cell in column:
            try:
                if cell.value:
                    width = max(width, len(str(cell.value)))
            except Exception:
                pass
        ws.column_dimensions[letter].width = min(width + 2, 50)


def _style_tags_header_row(ws):
    fill = PatternFill(start_color='366092', end_color='366092', fill_type='solid')
    font = Font(bold=True, color='FFFFFF')
    align = Alignment(horizontal='center', vertical='center')
    for cell in ws[1]:
        cell.fill = fill
        cell.font = font
        cell.alignment = align


def _write_tags_workbook(data_rows: List[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = _TAGS_SHEET
    ws.append(list(_TAGS_HEADERS))
    _style_tags_header_row(ws)
    for row in data_rows:
        ws.append(list(row))
    _autosize_sheet_columns(ws)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _row_is_header(row):
    names = []
    for value in row:
        if value is None:
            names.append('')
        else:
            names.append(str(value).strip().casefold())
    return 'filename' in names or 'tag_value' in names


def _rows_from_sheet(ws):
    rows = [row for row in ws.iter_rows(values_only=True)]
    if not rows:
        return []
    start = 1 if _row_is_header(rows[0]) else 0
    header = [str(value).strip() if value is not None else '' for value in rows[0]]
    index = {name: pos for pos, name in enumerate(header)}
    data = []
    for row in rows[start:]:
        if not any(value not in (None, '') for value in row):
            continue
        if start == 1:
            data.append([
                row[index[name]] if name in index and index[name] < len(row) else None
                for name in _TAGS_HEADERS
            ])
        else:
            data.append(list(row))
    return data


def merge_excel_sources(sources: Iterable[_ExcelSource]) -> Optional[bytes]:
    """Слияние нескольких *_tags.xlsx в один сводный файл"""
    files: List[_ExcelSource] = list(sources)
    if len(files) < 2:
        raise ValueError('Нужно минимум два Excel-файла для слияния.')

    data_rows: List[list] = []
    for source in files:
        wb = _open_excel_workbook(source)
        try:
            sheets = []
            if _TAGS_SHEET in wb.sheetnames:
                sheets.append(wb[_TAGS_SHEET])
            sheets.extend(ws for ws in wb.worksheets if ws.title != _TAGS_SHEET)
            for ws in sheets:
                found = _rows_from_sheet(ws)
                if found:
                    data_rows.extend(found)
                    break
        finally:
            wb.close()

    if not data_rows:
        return None
    return _write_tags_workbook(data_rows)


def _zip_ready(job):
    """Одиночный ZIP на карточке — только режим «Excel и PDF», оба файла готовы."""
    return (
        job.status == 'done'
        and job.output_mode == 'both'
        and bool(job.excel_file)
        and bool(job.result_pdf)
    )


def _bundle_zip_ready(job):
    """Пакетный ZIP отмеченных — Excel и/или «Excel и PDF», статус «Готово»."""
    if job.status != 'done':
        return False
    if job.output_mode == 'excel_only':
        return bool(job.excel_file)
    if job.output_mode == 'both':
        return bool(job.excel_file) and bool(job.result_pdf)
    return False


def _file_stem(job):
    return os.path.splitext(job.original_filename)[0]


def _zip_folder(job):
    return re.sub(r'[\\/:*?"<>|]+', '_', _file_stem(job)).strip(' .') or 'doc'


def _write_job_zip(archive, job, folder=None):
    stem = _file_stem(job)
    prefix = (folder.rstrip('/') + '/') if folder else ''
    if job.excel_file:
        with job.excel_file.open('rb') as fh:
            archive.writestr(prefix + stem + '_tags.xlsx', fh.read())
    if job.result_pdf:
        with job.result_pdf.open('rb') as fh:
            archive.writestr(prefix + stem + '_highlighted.pdf', fh.read())


def _combined_excel_name():
    stamp = timezone.localtime().strftime('%Y-%m-%d_%H-%M-%S')
    return 'сводка_результатов_%s.xlsx' % stamp


def _append_combined_excel(archive, jobs):
    excel_jobs = [j for j in jobs if j.excel_file]
    if len(excel_jobs) < 2:
        return
    sources = []
    for job in excel_jobs:
        with job.excel_file.open('rb') as fh:
            sources.append(fh.read())
    merged = merge_excel_sources(sources)
    if merged:
        archive.writestr(_combined_excel_name(), merged)


def _unique_folder(name, used):
    folder = name
    n = 2
    while folder in used:
        folder = '%s_%s' % (name, n)
        n += 1
    used.add(folder)
    return folder


def _bundle_zip_name():
    stamp = timezone.localtime().strftime('%Y-%m-%d_%H-%M-%S')
    return 'pdf_scan_%s.zip' % stamp


def _zip_response(jobs, download_name, folders=False):
    buf = io.BytesIO()
    used = set()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as archive:
        for job in jobs:
            folder = _unique_folder(_zip_folder(job), used) if folders else None
            _write_job_zip(archive, job, folder)
        if folders:
            _append_combined_excel(archive, jobs)
    buf.seek(0)
    return FileResponse(buf, as_attachment=True, filename=download_name)


def _job(request, pk):
    return get_object_or_404(PdfScanJob, pk=pk, user=request.user)


def _send(field, download_name, missing):
    if not field:
        raise Http404(missing)
    return FileResponse(field.open('rb'), as_attachment=True, filename=download_name)


def _allowed(value, choices):
    return value if value in {item[0] for item in choices} else None


def _remember_scan_prefs(request):
    """Запоминает выбор формы загрузки, в том числе при ошибке отправки."""
    profile = _allowed(request.POST.get('profile'), PdfScanJob.PROFILES)
    mode = _allowed(request.POST.get('processing_mode'), PdfScanJob.MODES)
    output = _allowed(request.POST.get('output_mode'), PdfScanJob.OUTPUTS)
    source = (request.POST.get('source_mode') or '').strip()
    if profile:
        request.session['pdf_scan_profile'] = profile
    if mode:
        request.session['pdf_scan_mode'] = mode
    if output:
        request.session['pdf_scan_output'] = output
    if source in ('upload', 'share'):
        request.session['pdf_scan_source'] = source


def _scan_prefs(request):
    last = None

    def last_job():
        nonlocal last
        if last is None:
            last = (
                PdfScanJob.objects.filter(user=request.user)
                .order_by('-created_at')
                .first()
            )
        return last

    profile = _allowed(request.session.get('pdf_scan_profile'), PdfScanJob.PROFILES)
    mode = _allowed(request.session.get('pdf_scan_mode'), PdfScanJob.MODES)
    output = _allowed(request.session.get('pdf_scan_output'), PdfScanJob.OUTPUTS)
    if not profile or not mode or not output:
        job = last_job()
        profile = profile or (job.profile if job else 'bhk')
        mode = mode or (job.processing_mode if job else 'docs')
        output = output or (job.output_mode if job else 'both')
    source = request.session.get('pdf_scan_source')
    if source not in ('upload', 'share'):
        source = 'upload'
    return {
        'profile': profile,
        'processing_mode': mode,
        'output_mode': output,
        'source_mode': source,
    }


@login_required
def scan_list(request):
    if request.method == 'POST' and request.POST.get('retry'):
        job = get_object_or_404(
            PdfScanJob, pk=request.POST.get('retry'), user=request.user,
        )
        if job.requeue():
            messages.success(request, 'Задание #%s снова в очереди.' % job.pk)
        else:
            messages.info(request, 'Повторно поставить в очередь можно после ошибки или отмены.')
        return redirect('pdf_scan:scan_list')

    if request.method == 'POST' and request.POST.get('do') == 'zip':
        ids = request.POST.getlist('pk')
        picked = list(
            PdfScanJob.objects.filter(user=request.user, pk__in=ids).order_by('pk')
        )
        ready = [job for job in picked if _bundle_zip_ready(job)]
        if not ready:
            messages.info(
                request,
                'Среди отмеченных нет готовых заданий (Excel или Excel и PDF).',
            )
            return redirect('pdf_scan:scan_list')
        if len(ready) == 1:
            return _zip_response(ready, _file_stem(ready[0]) + '.zip', folders=False)
        return _zip_response(ready, _bundle_zip_name(), folders=True)

    if request.method == 'POST' and request.POST.get('do') == 'drop':
        ids = request.POST.getlist('pk')
        qs = PdfScanJob.objects.filter(user=request.user, pk__in=ids)
        n = 0
        for job in qs:
            job.drop()
            n += 1
        if n:
            messages.success(request, 'Удалено заданий: %s' % n)
        else:
            messages.info(request, 'Ничего не отмечено.')
        return redirect('pdf_scan:scan_list')

    if request.method == 'POST':
        _remember_scan_prefs(request)
        form = PdfScanUploadForm(request.POST, uploaded_files=request.FILES.getlist('pdf_files'))
        if form.is_valid():
            data = form.cleaned_data
            made = []
            for f in data.get('pdf_files') or []:
                made.append(PdfScanJob.enqueue(
                    request.user, f, data['profile'], data['processing_mode'], data['output_mode'],
                ))
            for path in data.get('pdf_share_paths') or []:
                with path.open('rb') as fh:
                    made.append(PdfScanJob.enqueue(
                        request.user,
                        File(fh, name=path.name),
                        data['profile'],
                        data['processing_mode'],
                        data['output_mode'],
                    ))
            if len(made) == 1:
                messages.success(request, 'Задание #%s в очереди' % made[0].pk)
                return redirect('pdf_scan:scan_detail', pk=made[0].pk)
            messages.success(request, 'В очередь: %s шт' % len(made))
            return redirect('pdf_scan:scan_list')
    else:
        prefs = _scan_prefs(request)
        request.session['pdf_scan_profile'] = prefs['profile']
        form = PdfScanUploadForm(initial={
            'profile': prefs['profile'],
            'processing_mode': prefs['processing_mode'],
            'output_mode': prefs['output_mode'],
        })
        list_prefs = prefs
    if request.method == 'POST':
        list_prefs = _scan_prefs(request)

    return render(request, 'pdf_scan/scan_list.html', {
        'form': form,
        'scan_prefs': list_prefs,
        'jobs': PdfScanJob.objects.filter(user=request.user),
        'pdf_max_mb': settings.MAX_PDF_UPLOAD_SIZE // (1024 * 1024),
    })


@login_required
def scan_detail(request, pk):
    job = _job(request, pk)
    if request.method == 'POST' and request.POST.get('action') == 'requeue':
        if job.requeue():
            messages.success(request, 'Задание #%s снова в очереди.' % job.pk)
        else:
            messages.info(request, 'Повторно поставить в очередь можно после ошибки или отмены.')
        return redirect('pdf_scan:scan_detail', pk=pk)

    if request.method == 'POST' and request.POST.get('action') == 'cancel':
        if job.is_finished():
            messages.info(request, 'Уже завершено')
        else:
            job.status = 'cancelled'
            job.finished_at = timezone.now()
            job.save()
            messages.success(request, 'Задание #%s отменено' % job.pk)
        return redirect('pdf_scan:scan_detail', pk=pk)

    if request.method == 'POST' and request.POST.get('action') == 'delete':
        job.drop()
        messages.success(request, 'Задание удалено')
        return redirect('pdf_scan:scan_list')

    return render(request, 'pdf_scan/scan_detail.html', {'job': job})


@login_required
def scan_download(request, pk, kind):
    job = _job(request, pk)
    stem = os.path.splitext(job.original_filename)[0]
    if kind == 'excel':
        return _send(job.excel_file, stem + '_tags.xlsx', 'Excel ещё не готов')
    if kind == 'pdf':
        return _send(job.result_pdf, stem + '_highlighted.pdf', 'PDF ещё не готов')
    if kind == 'zip':
        if not _zip_ready(job):
            raise Http404('ZIP только для режима Excel и PDF, когда оба файла готовы')
        return _zip_response([job], _file_stem(job) + '.zip', folders=False)
    raise Http404()


@login_required
def api_scan_status(request, pk):
    job = _job(request, pk)
    return JsonResponse({
        'status': job.status,
        'status_display': job.get_status_display(),
        'progress': job.progress,
        'progress_caption': job.progress_caption(),
        'result_text': job.result_for_user(),
        'excel_ready': bool(job.excel_file),
        'pdf_ready': bool(job.result_pdf),
        'zip_ready': _zip_ready(job),
        'finished': job.is_finished(),
        'can_retry': job.can_requeue(),
        'updated_at': timezone.localtime(job.updated_at).strftime('%d.%m.%Y %H:%M:%S'),
    })


@login_required
def api_my_jobs(request):
    jobs = []
    for job in PdfScanJob.objects.filter(user=request.user):
        jobs.append({
            'id': job.pk,
            'status': job.status,
            'status_display': job.get_status_display(),
            'progress': job.progress,
            'finished': job.is_finished(),
            'excel_ready': bool(job.excel_file),
            'pdf_ready': bool(job.result_pdf),
            'zip_ready': _zip_ready(job),
            'can_retry': job.can_requeue(),
        })
    return JsonResponse({'jobs': jobs})


_TAG_CHECK_ERR = 'tag_check_error'


def _tag_profile(request):
    posted = _allowed(request.POST.get('profile'), PdfScanJob.PROFILES)
    if posted:
        return posted
    return _scan_prefs(request)['profile']


def _tag_counts(rows):
    hard = soft = none = 0
    for row in rows:
        status = row.get('validation_status')
        if status == 'hard':
            hard += 1
        elif status == 'soft':
            soft += 1
        else:
            none += 1
    return {'hard': hard, 'soft': soft, 'none': none}


def _tag_excel_name(source):
    stem = re.sub(r'[\\/:*?"<>|]+', '_', source or 'проверка_тегов').strip(' .')
    return (stem or 'проверка_тегов') + '_tags.xlsx'


def _tag_rows_xlsx(rows):
    data = []
    for row in rows:
        data.append([
            row.get('filename') or '',
            row.get('tag_value') or '',
            '',
            row.get('mask_id') if row.get('mask_id') != '' else '',
            row.get('mask_code') or '',
            row.get('validation_status') or '',
            row.get('errors') or '',
            '',
            'Нет',
            bool(row.get('found_in_engineering')),
        ])
    return _write_tags_workbook(data)


_PRIVATE_ALL_HEADERS = (
    'tag_name', 'class_name', 'validation_rule_ID', '3D Object Creation Location',
    'validation rule name in Russian', 'validation rule name in English',
    'errors_rus', 'errors_eng',
)
_PRIVATE_ERR_HEADERS = _PRIVATE_ALL_HEADERS

_NO_MASK_RU = 'тег не соответствует ни одной маске'
_TAG_NOT_IN_3D_RU = 'Тег отсутствует в 3D'
_NAMED_CHAR_RU = "Символ '%s' на позиции %s, в теге не допускается"
_UNKNOWN_CHAR_RE = re.compile(
    r'^Неизвестный символ на позиции (\d+), в теге не допускается$'
)
_OLD_SPACE_RE = re.compile(
    r"^Символ \((?:пробел|перенос строки|возврат каретки|табуляция|пробельный символ)\) "
    r"на позиции (\d+), в теге не допускается$"
)
_CLASS_TYPE_RU = "В 3D тип элемента '%s', нужен '%s'."
_CLASS_TYPE_EN = "3D element type is '{0}', expected '{1}'."
_PRIVATE_ERROR_LINE_SEP = '\n'


def _rewrite_error_line(text, tag=''):
    match = _UNKNOWN_CHAR_RE.fullmatch(text) or _OLD_SPACE_RE.fullmatch(text)
    if not match:
        return text
    try:
        idx = int(match.group(1)) - 1
    except (TypeError, ValueError):
        return text
    if idx < 0 or idx >= len(tag or ''):
        return text
    return _NAMED_CHAR_RU % (tag[idx], match.group(1))


def _split_error_parts(text, tag=''):
    parts = []
    for part in re.split(r';\s*|\n+', text or ''):
        part = _rewrite_error_line(part.strip(), tag)
        if part:
            parts.append(part)
    return parts


def _join_error_parts(parts):
    return _PRIVATE_ERROR_LINE_SEP.join(parts)


_ERROR_EN = (
    (
        re.compile(
            r"Символ '(.+)' \(кириллица\) на позиции (\d+)"
            r"(?:, ожидается '(.+)' \(латиница\))?$"
        ),
        "Character '{0}' (Cyrillic) at position {1}",
    ),
    (
        re.compile(
            r"Символ '(.+)' \(неправильное тире(?:, код U\+[0-9A-Fa-f]{4})?\) "
            r"на позиции (\d+)(?:, ожидается '-' \(U\+002D\))?$"
        ),
        "Character '{0}' (wrong dash) at position {1}",
    ),
    (
        re.compile(
            r"Символ 'O' \(буква\) на позиции (\d+)"
            r"(?:, ожидается '0' \(цифра\))?$"
        ),
        "Character 'O' (letter) at position {0}",
    ),
    (
        re.compile(
            r"Символ '0' \(цифра\) на позиции (\d+)"
            r"(?:, ожидается 'O' \(буква\))?$"
        ),
        "Character '0' (digit) at position {0}",
    ),
    (
        re.compile(r'^тег не соответствует ни одной маске$'),
        'Tag does not match any mask',
    ),
    (
        re.compile(r"^Символ '(.*)' на позиции (\d+), в теге не допускается$"),
        "Character '{0}' at position {1}",
    ),
    (
        re.compile(r'^Неизвестный символ на позиции (\d+), в теге не допускается$'),
        'Unknown character at position {0}',
    ),
    (
        re.compile(r'^Тег отсутствует в 3D$'),
        'Tag is not present in 3D',
    ),
    (
        re.compile(
            r"^В 3D тип элемента '([^']*)', нужен '([^']*)'\.$"
        ),
        _CLASS_TYPE_EN,
    ),
)


def translate_error_to_english(text_ru):
    text = (text_ru or '').strip()
    if not text:
        return ''
    translated_parts = []
    for part in _split_error_parts(text):
        translated = part
        for pattern, template in _ERROR_EN:
            match = pattern.fullmatch(part)
            if match:
                translated = template.format(*match.groups())
                break
        translated_parts.append(translated)
    return _join_error_parts(translated_parts)


def _private_error_ru(row):
    lines = []
    for line in row.get('error_lines') or []:
        text = str(line).strip()
        if text:
            lines.append(text)
    if lines:
        return _join_error_parts(lines)
    text = str(row.get('errors') or '').strip()
    if text:
        return _join_error_parts(_split_error_parts(text))
    if row.get('validation_status') not in ('hard', 'soft'):
        return _NO_MASK_RU
    return ''


def _class_type_error(class_name, element_type, class_library):
    required = compare_class_and_element_type(class_name, element_type, class_library)
    if not required:
        return ''
    actual = (element_type or '').strip()
    return _CLASS_TYPE_RU % (actual, required)


def _3d_tag_fields(value):
    if isinstance(value, dict):
        return (value.get('element_type') or ''), (value.get('location') or '')
    return (value or ''), ''


def enrich_private_export_row(
    row, class_name=None, in_3d_present=None, found_in_3d=None,
    element_type=None, class_library=None, location_3d=None,
):
    item = dict(row)
    if class_name is not None:
        item['class_name'] = (class_name or '').strip() or None
    item['validation_rule_ID'] = str(item.get('mask_code') or '').strip() or 'N/A'
    parts = _split_error_parts(_private_error_ru(item), item.get('tag_value') or '')
    if item['validation_rule_ID'] == 'N/A':
        location_3d = None
    elif found_in_3d is False:
        parts.append(_TAG_NOT_IN_3D_RU)
    elif found_in_3d is True and class_library is not None:
        issue = _class_type_error(item.get('class_name'), element_type, class_library)
        if issue:
            parts.append(issue)
    err = _join_error_parts(parts)
    item['errors_rus'] = err or None
    item['errors_eng'] = translate_error_to_english(err) if err else None
    if item['validation_rule_ID'] == 'N/A':
        item['validation_rule_name_ru'] = None
        item['validation_rule_name_en'] = None
    else:
        item['validation_rule_name_ru'] = str(item.get('name_ru') or '').strip() or None
        item['validation_rule_name_en'] = str(item.get('name_en') or '').strip() or None
    item['location_3d'] = (location_3d or '').strip() or None
    return item


def enrich_private_export_rows(worker_rows, source_entries, tags_3d=None, class_library=None):
    padded = list(source_entries) + [{}] * max(0, len(worker_rows) - len(source_entries))
    rows = []
    for row, entry in zip(worker_rows, padded):
        found_in_3d = None
        element_type = None
        location_3d = None
        source_tag = (entry.get('tag_value') or '').strip()
        if source_tag:
            row = dict(row)
            row['tag_value'] = source_tag
        if tags_3d is not None:
            tag = source_tag or (row.get('tag_value') or '').strip()
            found_in_3d = tag in tags_3d
            if found_in_3d:
                element_type, location_3d = _3d_tag_fields(tags_3d.get(tag))
        rows.append(enrich_private_export_row(
            row,
            entry.get('class_name'),
            entry.get('in_3d_present'),
            found_in_3d=found_in_3d,
            element_type=element_type,
            class_library=class_library,
            location_3d=location_3d,
        ))
    return rows


def _expand_private_row_for_excel(row):
    """Одна строка Excel на каждое замечание; тег без ошибок — одна строка с пустыми errors_*."""
    base = {
        'tag_value': row.get('tag_value') or '',
        'class_name': row.get('class_name'),
        'validation_rule_ID': row.get('validation_rule_ID'),
        'validation_rule_name_ru': row.get('validation_rule_name_ru'),
        'validation_rule_name_en': row.get('validation_rule_name_en'),
        'location_3d': row.get('location_3d'),
    }
    parts = _split_error_parts(row.get('errors_rus') or '')
    if not parts:
        yield {**base, 'errors_rus': None, 'errors_eng': None}
        return
    for ru in parts:
        yield {
            **base,
            'errors_rus': ru,
            'errors_eng': translate_error_to_english(ru),
        }


def _style_private_sheet(ws):
    _style_tags_header_row(ws)
    ws.row_dimensions[1].height = 22
    ws.freeze_panes = 'A2'
    if ws.max_row and ws.max_column:
        ws.auto_filter.ref = ws.dimensions
    data_align = Alignment(vertical='center', wrap_text=True)
    for column in ws.columns:
        letter = column[0].column_letter
        width = len(str(column[0].value or ''))
        for cell in column:
            text = '' if cell.value is None else str(cell.value)
            width = max(width, len(text))
            if cell.row > 1:
                cell.alignment = data_align
        ws.column_dimensions[letter].width = min(max(width + 2, 14), 70)


def _write_private_comments_workbook(rows):
    wb = Workbook()
    all_ws = wb.active
    all_ws.title = 'Все теги'
    all_ws.append(list(_PRIVATE_ALL_HEADERS))
    err_ws = wb.create_sheet('Ошибки')
    err_ws.append(list(_PRIVATE_ERR_HEADERS))
    for row in rows:
        for excel_row in _expand_private_row_for_excel(row):
            values = [
                excel_row['tag_value'],
                excel_row['class_name'],
                excel_row['validation_rule_ID'],
                excel_row['location_3d'],
                excel_row['validation_rule_name_ru'],
                excel_row['validation_rule_name_en'],
                excel_row['errors_rus'],
                excel_row['errors_eng'],
            ]
            all_ws.append(values)
            if excel_row['errors_rus'] and excel_row['errors_rus'] != _NO_MASK_RU:
                err_ws.append(values)
    _style_private_sheet(all_ws)
    _style_private_sheet(err_ws)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _profile_labels():
    return dict(PdfScanJob.PROFILES)


def _tag_page(request, profile, result, token, template, extra=None):
    rows = result.get('rows') or []
    labels = _profile_labels()
    ctx = {
        'profile': profile,
        'profile_label': labels.get(profile, profile),
        'profile_labels_json': json.dumps(labels, ensure_ascii=False),
        'result': result,
        'counts': _tag_counts(rows),
        'token': token,
    }
    if extra:
        ctx.update(extra)
    return render(request, template, ctx)


@login_required
def api_scan_prefs(request):
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])
    _remember_scan_prefs(request)
    prefs = _scan_prefs(request)
    labels = _profile_labels()
    profile = prefs['profile']
    return JsonResponse({
        'profile': profile,
        'profile_label': labels.get(profile, profile),
    })


def _tag_check(request, token, page):
    home = page['home']
    err_key = page['err_key']
    source_name = page['source']
    if request.method == 'POST':
        action = request.POST.get('do') or 'one'
        profile = _tag_profile(request)
        request.session['pdf_scan_profile'] = profile
        if action == 'clear':
            drop_result(request.POST.get('token') or token or '')
            request.session.pop(err_key, None)
            return redirect(home)

        typed = ''
        if action != 'file':
            typed = (request.POST.get('tag') or '').strip()
        payload = {
            'profile': profile,
            'mode': 'file' if action == 'file' else 'one',
            'source': source_name,
            'rows': [],
            'warning': '',
            'truncated': False,
        }
        try:
            if action == 'file':
                upload = request.FILES.get('tag_file')
                if not upload:
                    raise TagCheckError('Сначала выберите файл с тегами.')
                tags, truncated, source = tags_from_upload(upload)
                rows, warning = check_many(profile, tags, source, True)
                payload['source'] = source
                payload['truncated'] = truncated
            else:
                if not typed:
                    raise TagCheckError('Введите тег.')
                if len(typed) > 400:
                    raise TagCheckError('Слишком длинный тег.')
                rows, warning = check_many(profile, [typed], source_name, False)
            payload['rows'] = rows
            payload['warning'] = warning
        except TagCheckError as exc:
            request.session[err_key] = {
                'error': str(exc),
                'typed': typed,
                'profile': profile,
            }
            return redirect(home)
        request.session.pop(err_key, None)
        saved = save_result(request.user.pk, payload, _tag_rows_xlsx(rows))
        return redirect(page['result'], token=saved)

    if token:
        saved = load_result(request.user.pk, token)
        if not saved:
            request.session[err_key] = {
                'error': 'Результат устарел или недоступен. Проверьте тег ещё раз.',
                'typed': '',
                'profile': _tag_profile(request),
            }
            return redirect(home)
        profile = _allowed(saved.get('profile'), PdfScanJob.PROFILES) or _tag_profile(request)
        return _tag_page(request, profile, saved, token, page['template'])

    err = request.session.pop(err_key, None) or {}
    profile = _allowed(err.get('profile'), PdfScanJob.PROFILES) or _tag_profile(request)
    return _tag_page(request, profile, {
        'error': err.get('error') or '',
        'typed': err.get('typed') or '',
        'rows': [],
    }, '', page['template'])


_TAG_PUBLIC = {
    'template': 'pdf_scan/tag_check.html',
    'err_key': _TAG_CHECK_ERR,
    'home': 'pdf_scan:tag_check',
    'result': 'pdf_scan:tag_check_result',
    'source': 'Проверка тегов',
}

_TAG_PRIVATE = {
    'template': 'pdf_scan/tag_check_private.html',
    'err_key': 'tag_check_private_error',
    'home': 'pdf_scan:tag_check_private',
    'result': 'pdf_scan:tag_check_private_result',
    'source': 'Проверка тегов (private)',
}
_PRIVATE_PROFILE = 'gpng'


@login_required
def tag_check(request, token=None):
    return _tag_check(request, token, _TAG_PUBLIC)


def _private_forbidden(request):
    messages.error(request, 'Проверка тегов (private) для этой учётной записи недоступна.')
    return redirect('pdf_scan:scan_list')


@login_required
def tag_check_private(request, token=None):
    if not private_tag_check_allowed(request.user):
        return _private_forbidden(request)
    page = _TAG_PRIVATE
    err_key = page['err_key']
    home = page['home']
    source_name = page['source']
    private_csv = (
        getattr(settings, 'TAG_CHECK_PRIVATE_CSV_DISPLAY', '')
        or getattr(settings, 'TAG_CHECK_PRIVATE_CSV', '')
        or ''
    )
    private_3d_csv = (
        getattr(settings, 'TAG_CHECK_PRIVATE_3D_CSV_DISPLAY', '')
        or getattr(settings, 'TAG_CHECK_PRIVATE_3D_CSV', '')
        or ''
    )
    private_export_dir = (
        getattr(settings, 'TAG_CHECK_PRIVATE_EXPORT_DISPLAY', '')
        or getattr(settings, 'TAG_CHECK_PRIVATE_EXPORT_DIR', '')
        or ''
    )
    if request.method == 'POST':
        action = request.POST.get('do') or 'run'
        profile = _PRIVATE_PROFILE
        if action == 'clear':
            drop_result(request.POST.get('token') or token or '')
            request.session.pop(err_key, None)
            return redirect(home)

        payload = {
            'profile': profile,
            'mode': 'file',
            'source': source_name,
            'rows': [],
            'warning': '',
            'truncated': False,
        }
        try:
            entries, truncated, source = tags_from_private_csv()
            tags_3d = tags_from_3d_csv()
            class_library = class_library_from_settings()
            tags = [item['tag_value'] for item in entries]
            rows, warning = check_many(profile, tags, source, True)
            rows = enrich_private_export_rows(rows, entries, tags_3d, class_library)
            payload['source'] = source
            payload['truncated'] = truncated
            payload['rows'] = rows
            payload['warning'] = warning
            xlsx_bytes = _write_private_comments_workbook(rows)
            export_path, export_file = export_private_tag_check(xlsx_bytes)
            shown_dir = private_export_dir.rstrip('\\/')
            if shown_dir:
                sep = '\\' if '\\' in shown_dir or shown_dir.startswith('//') else '/'
                export_path = shown_dir + sep + export_file
        except TagCheckError as exc:
            request.session[err_key] = {
                'error': str(exc),
                'profile': profile,
            }
            return redirect(home)
        payload['export_path'] = export_path
        payload['export_file'] = export_file
        request.session.pop(err_key, None)
        saved = save_result(request.user.pk, payload, xlsx_bytes)
        return redirect(page['result'], token=saved)

    extra = {
        'private_csv_path': private_csv,
        'private_3d_csv_path': private_3d_csv,
        'private_export_dir': private_export_dir,
        'private_max_tags': _PRIVATE_MAX_TAGS,
    }
    if token:
        saved = load_result(request.user.pk, token)
        if not saved:
            request.session[err_key] = {
                'error': 'Результат устарел или недоступен. Запустите проверку ещё раз.',
                'profile': _PRIVATE_PROFILE,
            }
            return redirect(home)
        return _tag_page(request, _PRIVATE_PROFILE, saved, token, page['template'], extra)

    err = request.session.pop(err_key, None) or {}
    return _tag_page(request, _PRIVATE_PROFILE, {
        'error': err.get('error') or '',
        'rows': [],
    }, '', page['template'], extra)


def _tag_excel(request, token, home):
    path, source = excel_file(request.user.pk, token)
    if not path:
        return redirect(home)
    return FileResponse(open(path, 'rb'), as_attachment=True, filename=_tag_excel_name(source))


@login_required
def tag_check_excel(request, token):
    return _tag_excel(request, token, _TAG_PUBLIC['home'])


@login_required
def tag_check_private_excel(request, token):
    if not private_tag_check_allowed(request.user):
        return _private_forbidden(request)
    path, source = excel_file(request.user.pk, token)
    if not path:
        return redirect(_TAG_PRIVATE['home'])
    saved = load_result(request.user.pk, token) or {}
    filename = saved.get('export_file') or _tag_excel_name(source)
    return FileResponse(open(path, 'rb'), as_attachment=True, filename=filename)