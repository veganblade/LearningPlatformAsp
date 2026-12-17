"""Чтение файла с тегами, запрос проверки на воркер и временные файлы результата."""

import csv
import io
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.request
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from openpyxl import load_workbook

from .models import PdfScanJob
from .share_paths import apply_share_map, _as_os_path

_MAX_TAGS = 5000
_MAX_BYTES = 5 * 1024 * 1024
_PRIVATE_MAX_TAGS = 200000
_RESULT_TTL = 30 * 60
_TOKEN_RE = re.compile(r'^[A-Za-z0-9_-]{8,80}$')

_HEADER_NAMES = {
    'tag', 'tag_value', 'tag_name', 'тег', 'наименование', 'обозначение',
}
_CLASS_HEADER_NAMES = {
    'class_name', 'classname', 'tag_class_name', 'class', 'класс',
    'имя класса', 'class name', 'tagclassname', 'наименование класса',
}


def _normalize_header(value):
    if value is None:
        return ''
    text = str(value).strip().lower()
    return re.sub(r'[\s_]+', '', text)


_TAG_HEADERS_NORM = frozenset(_normalize_header(h) for h in _HEADER_NAMES)
_CLASS_HEADERS_NORM = frozenset(_normalize_header(h) for h in _CLASS_HEADER_NAMES)
# Колонка I в reporttagsAE.csv — «Соответствие 3D–AE» (✓ / -).
_REPORTTAGS_IN_3D_COL = 8
_IN_3D_HEADER = 'Соответствие 3D–AE'
_IN_3D_HEADER_NORM = _normalize_header(_IN_3D_HEADER)
_IN_3D_MARK_PRESENT = '✓'


def _csv_delimiter(sample):
    return ';' if sample.count(';') > sample.count(',') else ','


def _find_csv_columns(header_row):
    tag_col = None
    class_col = None
    for idx, cell in enumerate(header_row):
        key = _normalize_header(cell)
        if key in _TAG_HEADERS_NORM and tag_col is None:
            tag_col = idx
        if key in _CLASS_HEADERS_NORM and class_col is None:
            class_col = idx
    if tag_col is None and header_row:
        tag_col = 0
    return tag_col, class_col


def _find_in_3d_column(header_row):
    if not header_row:
        return None
    for idx, cell in enumerate(header_row):
        if _normalize_header(cell) == _IN_3D_HEADER_NORM:
            return idx
    if len(header_row) > _REPORTTAGS_IN_3D_COL:
        return _REPORTTAGS_IN_3D_COL
    return None


def _parse_in_3d_present(cell):
    return (cell or '').strip() == _IN_3D_MARK_PRESENT


def _parse_private_csv_rows(raw):
    text = _decode(raw)
    delim = _csv_delimiter(text[:2000])
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    if not rows:
        return []
    header = rows[0]
    tag_col, class_col = _find_csv_columns(header)
    in_3d_col = _find_in_3d_column(header)
    entries = []
    for row in rows[1:]:
        if not row or tag_col is None or tag_col >= len(row):
            continue
        tag = (row[tag_col] or '').strip()
        if not tag:
            continue
        class_name = ''
        if class_col is not None and class_col < len(row):
            class_name = (row[class_col] or '').strip()
        in_3d_present = None
        if in_3d_col is not None and in_3d_col < len(row):
            in_3d_present = _parse_in_3d_present(row[in_3d_col])
        entries.append({
            'tag_value': tag,
            'class_name': class_name,
            'in_3d_present': in_3d_present,
        })
    return entries


class TagCheckError(Exception):
    pass


def _profile_title(profile):
    return dict(PdfScanJob.PROFILES).get(profile, profile)


def check_many(profile, tags, source_name, from_file):
    url = os.environ['TAG_CHECK_WORKER_URL'].strip()
    token = os.environ['TAG_CHECK_TOKEN'].strip()
    body = json.dumps({
        'profile': profile,
        'tags': list(tags),
        'source': source_name,
        'from_file': bool(from_file),
    }).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=body,
        method='POST',
        headers={
            'Authorization': 'Bearer %s' % token,
            'Content-Type': 'application/json',
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        detail = ''
        try:
            detail = json.loads(exc.read().decode('utf-8')).get('error') or ''
        except Exception:
            detail = ''
        if exc.code == 403:
            raise TagCheckError('Воркер отклонил токен.')
        raise TagCheckError(detail or 'Воркер не смог проверить теги.')
    except TagCheckError:
        raise
    except Exception:
        raise TagCheckError('Не удалось связаться с воркером (%s).' % _profile_title(profile))
    rows = payload.get('rows') or []
    return rows, payload.get('warning') or ''


def _result_dir():
    root = os.path.join(settings.MEDIA_ROOT, 'tag_check')
    os.makedirs(root, exist_ok=True)
    return root


def _token_ok(token):
    return bool(token) and _TOKEN_RE.match(token)


def purge_results():
    root = _result_dir()
    now = time.time()
    for name in os.listdir(root):
        path = os.path.join(root, name)
        try:
            if now - os.path.getmtime(path) > _RESULT_TTL:
                os.remove(path)
        except OSError:
            pass


def save_result(user_id, payload, xlsx_bytes):
    purge_results()
    token = secrets.token_urlsafe(16)
    body = {
        'user_id': user_id,
        'profile': payload['profile'],
        'mode': payload['mode'],
        'source': payload['source'],
        'rows': payload['rows'],
        'warning': payload.get('warning') or '',
        'truncated': bool(payload.get('truncated')),
    }
    if payload.get('export_path'):
        body['export_path'] = payload['export_path']
    if payload.get('export_file'):
        body['export_file'] = payload['export_file']
    root = _result_dir()
    json_path = os.path.join(root, token + '.json')
    with open(json_path, 'w', encoding='utf-8') as fh:
        json.dump(body, fh, ensure_ascii=False)
    with open(os.path.join(root, token + '.xlsx'), 'wb') as fh:
        fh.write(xlsx_bytes)
    return token


def load_result(user_id, token):
    if not _token_ok(token):
        return None
    path = os.path.join(_result_dir(), token + '.json')
    if not os.path.isfile(path):
        return None
    try:
        if time.time() - os.path.getmtime(path) > _RESULT_TTL:
            drop_result(token)
            return None
        with open(path, 'r', encoding='utf-8') as fh:
            body = json.load(fh)
    except (OSError, ValueError):
        return None
    if body.get('user_id') != user_id:
        return None
    return body


def excel_file(user_id, token):
    body = load_result(user_id, token)
    if not body:
        return None, None
    path = os.path.join(_result_dir(), token + '.xlsx')
    if not os.path.isfile(path):
        return None, None
    return path, body.get('source') or 'проверка_тегов'


def drop_result(token):
    if not _token_ok(token):
        return
    root = _result_dir()
    for suffix in ('.json', '.xlsx'):
        path = os.path.join(root, token + suffix)
        try:
            os.remove(path)
        except OSError:
            pass


def _skip_header(value, is_first):
    if is_first and value.lower() in _HEADER_NAMES:
        return True
    return False


def _tags_xlsx(uploaded):
    try:
        wb = load_workbook(uploaded, read_only=True, data_only=True)
    except Exception:
        raise TagCheckError('Не удалось прочитать Excel.')
    try:
        ws = wb.active
        if ws is None:
            return []
        tags = []
        first = True
        for row in ws.iter_rows(min_row=1, max_col=1, values_only=True):
            val = row[0] if row else None
            if val is None:
                continue
            text = str(val).strip()
            if not text:
                continue
            if _skip_header(text, first):
                first = False
                continue
            first = False
            tags.append(text)
        return tags
    finally:
        wb.close()


def _decode(raw):
    return raw.decode('utf-8-sig', errors='replace')


def _tags_txt(raw):
    tags = []
    first = True
    for line in _decode(raw).splitlines():
        text = line.strip()
        if not text:
            continue
        if _skip_header(text, first):
            first = False
            continue
        first = False
        tags.append(text)
    return tags


def _tags_csv(raw):
    text = _decode(raw)
    sample = text[:2000]
    delim = ';' if sample.count(';') > sample.count(',') else ','
    tags = []
    first = True
    for row in csv.reader(io.StringIO(text), delimiter=delim):
        if not row:
            continue
        cell = (row[0] or '').strip()
        if not cell:
            continue
        if _skip_header(cell, first):
            first = False
            continue
        first = False
        tags.append(cell)
    return tags


def _tags_csv_first_column_skip_header_row(raw):
    """Первая строка — заголовок столбца, теги с первого столбца со 2-й строки."""
    text = _decode(raw)
    sample = text[:2000]
    delim = ';' if sample.count(';') > sample.count(',') else ','
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    tags = []
    for row in rows[1:]:
        if not row:
            continue
        cell = (row[0] or '').strip()
        if cell:
            tags.append(cell)
    return tags


def _share_path(configured):
    share_map = getattr(settings, 'PDF_SCAN_SHARE_MAP', ()) or ()
    mapped = apply_share_map((configured or '').strip(), share_map)
    return Path(_as_os_path(mapped))


def _join_unc(base, name):
    base = (base or '').rstrip('\\/')
    if not base:
        return name
    if '\\' in base or base.startswith('//'):
        return base + '\\' + name
    return base + '/' + name


def private_export_filename(when=None):
    day = when or timezone.localdate()
    prefix = getattr(settings, 'TAG_CHECK_PRIVATE_EXPORT_PREFIX', 'commentsASP') or 'commentsASP'
    return '%s_%s.xlsx' % (prefix, day.isoformat())


def export_private_tag_check(xlsx_bytes, when=None):
    configured = (getattr(settings, 'TAG_CHECK_PRIVATE_EXPORT_DIR', '') or '').strip()
    filename = private_export_filename(when)
    (_share_path(configured) / filename).write_bytes(xlsx_bytes)
    return _join_unc(configured, filename), filename


_LIBRARY_SHEET = '1. Библиотека классов'
_LIBRARY_HEADER_ROWS = 3
_LIBRARY_EN_COL = 1
_LIBRARY_RU_COL = 2
_LIBRARY_TYPE_COL = 11
_LIBRARY_STATUS_COL = 14
_DEPRECATED_STATUS = 'Упразднён / Deprecated'
_SHARE_LIBRARY_RE = re.compile(
    r'^(https?://[^/]+)/:x:/g/personal/([^/]+)/([^/?#]+)',
)


_3D_LOCATION_HEADER = _normalize_header('Расположение в 3D')


def _parse_3d_tag_types(raw):
    text = _decode(raw)
    rows = list(csv.reader(io.StringIO(text), delimiter=_csv_delimiter(text[:2000])))
    location_col = None
    if rows:
        for idx, cell in enumerate(rows[0]):
            if _normalize_header(cell) == _3D_LOCATION_HEADER:
                location_col = idx
                break
    result = {}
    for row in rows[1:]:
        if not row:
            continue
        tag = (row[0] or '').strip()
        if not tag:
            continue
        element_type = (row[1] or '').strip() if len(row) > 1 else ''
        location = ''
        if location_col is not None and location_col < len(row):
            location = (row[location_col] or '').strip()
        result[tag] = {'element_type': element_type, 'location': location}
    return result


def tags_from_3d_csv():
    path = _share_path(getattr(settings, 'TAG_CHECK_PRIVATE_3D_CSV', ''))
    return _parse_3d_tag_types(path.read_bytes())


def _cell(row, index):
    if not row or index >= len(row) or row[index] is None:
        return ''
    return str(row[index]).strip()


def _allowed_type_keys(raw):
    keys = set()
    for part in str(raw or '').split('/'):
        key = part.strip()
        if key:
            keys.add(key)
    return frozenset(keys)


def compare_class_and_element_type(class_name, element_type, library):
    key = (class_name or '').strip()
    entry = library.get(key) if key else None
    if not entry:
        return None
    allowed, required = entry
    element = (element_type or '').strip()
    if element and element in allowed:
        return None
    return (required or '').strip() or None


def _sharepoint_download_url(url):
    url = (url or '').strip()
    match = _SHARE_LIBRARY_RE.match(url)
    host, user, token = match.groups()
    return '%s/personal/%s/_layouts/15/download.aspx?share=%s' % (host, user, token)


def parse_class_library(raw):
    wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        rows = list(wb[_LIBRARY_SHEET].iter_rows(values_only=True))
    finally:
        wb.close()
    buckets = {}
    for row in rows[_LIBRARY_HEADER_ROWS:]:
        stored = _cell(row, _LIBRARY_TYPE_COL)
        status = _cell(row, _LIBRARY_STATUS_COL)
        for name in (_cell(row, _LIBRARY_RU_COL), _cell(row, _LIBRARY_EN_COL)):
            if name:
                buckets.setdefault(name, []).append((stored, status))
    library = {}
    for key, entries in buckets.items():
        chosen = entries
        if len(entries) > 1:
            active = [item for item in entries if item[1] != _DEPRECATED_STATUS]
            if active:
                chosen = active
        values = {item[0] for item in chosen}
        allowed = frozenset().union(*(_allowed_type_keys(value) for value in values))
        texts = sorted(value for value in values if value)
        library[key] = (allowed, ', '.join(texts))
    return library


def _download_class_library(url):
    request = urllib.request.Request(_sharepoint_download_url(url))
    with urllib.request.urlopen(request, timeout=60) as resp:
        return resp.read()


def class_library_from_settings():
    raw = _download_class_library(settings.TAG_CHECK_CLASS_LIBRARY_URL)
    return parse_class_library(raw)


def tags_from_private_csv():
    """Читает CSV: тег + class_name (второй столбец или колонка по заголовку)."""
    configured = getattr(settings, 'TAG_CHECK_PRIVATE_CSV', '')
    path = _share_path(configured)
    entries = _parse_private_csv_rows(path.read_bytes())
    truncated = len(entries) > _PRIVATE_MAX_TAGS
    if truncated:
        entries = entries[:_PRIVATE_MAX_TAGS]
    source = os.path.splitext(path.name)[0] or 'reporttagsAE'
    return entries, truncated, source


def tags_from_upload(uploaded):
    name = os.path.basename(uploaded.name or '')
    lower = name.lower()
    if lower.endswith('.xlsm'):
        raise TagCheckError('Формат .xlsm не принимается. Сохраните файл как .xlsx.')
    if uploaded.size > _MAX_BYTES:
        raise TagCheckError('Файл больше 5 МБ.')
    if lower.endswith('.xlsx'):
        tags = _tags_xlsx(uploaded)
    elif lower.endswith('.csv'):
        tags = _tags_csv(uploaded.read())
    elif lower.endswith('.txt'):
        tags = _tags_txt(uploaded.read())
    else:
        raise TagCheckError('Нужен файл .xlsx, .txt или .csv.')
    if not tags:
        raise TagCheckError('В файле не найдено ни одного тега.')
    truncated = len(tags) > _MAX_TAGS
    if truncated:
        tags = tags[:_MAX_TAGS]
    source = os.path.splitext(name)[0] or 'Проверка тегов'
    return tags, truncated, source
