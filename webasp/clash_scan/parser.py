"""
Парсер отчётов Navisworks Clash Detective (HTML и XML).
HTML-формат: строки конфликтов = tr.contentRow в table.mainTable, 22 колонки.
Использует lxml (если доступен) для толерантности к невалидному HTML.
Извлекает превью-картинку из первой ячейки каждой строки.
"""
import re
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET


def detect_format(file_path):
    with open(file_path, 'rb') as f:
        head = f.read(4096).decode('utf-8', errors='ignore').lower()
    if '<?xml' in head or '<exchange' in head or '<clashdetective' in head:
        return 'xml'
    return 'html'


def parse_file(file_path):
    if detect_format(file_path) == 'xml':
        return parse_xml(file_path)
    return parse_html(file_path)


# ==================== HTML ====================

def parse_html(file_path):
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        html = f.read()

    try:
        soup = BeautifulSoup(html, 'lxml')
    except Exception:
        soup = BeautifulSoup(html, 'html.parser')

    # Имя теста
    test_name = 'Проверка'
    summary = soup.find('table', class_='testSummaryTable')
    if summary:
        name_td = summary.find('td', class_='testName')
        if name_td and name_td.get_text(strip=True):
            test_name = name_td.get_text(strip=True)

    main_table = soup.find('table', class_='mainTable')
    if not main_table:
        return []

    # === 1. Определяем карту колонок по заголовкам ===
    # Ищем последнюю строку headerRow в mainTable — в ней названия колонок
    header_rows = main_table.find_all('tr', class_='headerRow')
    if not header_rows:
        return []

    header_cells = header_rows[-1].find_all(['td', 'th'])

    col_map = {}   # {index: 'field_name'}
    field_idx = 0
    last_general_prefix = 'general'  # для распознавания "item1/item2" по позиции
    side = None  # 'item1' или 'item2'

    # Первая строка заголовков содержит "Элемент 1" и "Элемент 2" с colspan
    group_row = header_rows[-2] if len(header_rows) >= 2 else None
    if group_row:
        # Определяем границы item1 и item2 по групповым ячейкам
        col_cursor = 0
        item1_start = item1_end = item2_start = item2_end = None
        for gc in group_row.find_all('td'):
            colspan = int(gc.get('colspan', 1) or 1)
            cls = ' '.join(gc.get('class') or [])
            text = gc.get_text(strip=True).lower()
            if 'item1headergroup' in cls or 'элемент 1' in text:
                item1_start = col_cursor
                item1_end = col_cursor + colspan - 1
            elif 'item2headergroup' in cls or 'элемент 2' in text:
                item2_start = col_cursor
                item2_end = col_cursor + colspan - 1
            col_cursor += colspan

    # Разворачиваем последнюю строку заголовков с учётом colspan
    flat_headers = []
    for h in header_cells:
        colspan = int(h.get('colspan', 1) or 1)
        text = h.get_text(' ', strip=True)
        for _ in range(colspan):
            flat_headers.append(text)

    # Строим карту: индекс -> имя поля
    col_map = {}
    for idx, raw in enumerate(flat_headers):
        name = raw.strip().lower()

        # Определяем сторону
        if item1_start is not None and item1_start <= idx <= item1_end:
            side = 'item1'
        elif item2_start is not None and item2_start <= idx <= item2_end:
            side = 'item2'
        else:
            side = None

        # Распознаём известные поля
        if 'изображение' in name or 'image' in name:
            col_map[idx] = 'image'
        elif 'наименование конфликта' in name or 'clash name' in name:
            col_map[idx] = 'clash_name'
        elif name == 'статус' or name == 'status':
            col_map[idx] = 'status'
        elif 'расстояние' in name or 'distance' in name:
            col_map[idx] = 'distance'
        elif 'расположение сетки' in name or 'grid' in name:
            col_map[idx] = 'grid_location'
        elif 'приоритет' in name or 'priority' in name:
            col_map[idx] = 'priority'
        elif 'дата обнаружения' in name or 'date' in name:
            col_map[idx] = 'date'
        elif 'точка конфликта' in name or 'clash point' in name:
            col_map[idx] = 'clash_point'
        # === Item1 / Item2 поля ===
        elif 'идентификатор элемента' in name and side == 'item1':
            col_map[idx] = 'item1_guid'
        elif 'идентификатор элемента' in name and side == 'item2':
            col_map[idx] = 'item2_guid'
        elif 'слой' in name and side == 'item1':
            col_map[idx] = 'item1_layer'
        elif 'слой' in name and side == 'item2':
            col_map[idx] = 'item2_layer'
        elif 'путь' in name and side == 'item1':
            col_map[idx] = 'item1_path'
        elif 'путь' in name and side == 'item2':
            col_map[idx] = 'item2_path'
        elif 'элемент имя' in name and side == 'item1':
            col_map[idx] = 'item1_name'
        elif 'элемент имя' in name and side == 'item2':
            col_map[idx] = 'item2_name'
        elif 'элемент тип' in name and side == 'item1':
            col_map[idx] = 'item1_type'
        elif 'элемент тип' in name and side == 'item2':
            col_map[idx] = 'item2_type'
        # === Quick Properties / AVEVA ===
        elif 'grs_bore' in name and side == 'item1':
            col_map[idx] = 'item1_grs_bore'
        elif 'grs_bore' in name and side == 'item2':
            col_map[idx] = 'item2_grs_bore'
        elif 'grs_desc' in name and side == 'item1':
            col_map[idx] = 'item1_grs_desc'
        elif 'grs_desc' in name and side == 'item2':
            col_map[idx] = 'item2_grs_desc'
        elif 'grs_sequ' in name and side == 'item1':
            col_map[idx] = 'item1_grs_sequ'
        elif 'grs_sequ' in name and side == 'item2':
            col_map[idx] = 'item2_grs_sequ'

    # === 2. Парсим строки contentRow ===
    rows = []
    for tr in main_table.find_all('tr'):
        classes = tr.get('class') or []
        if 'contentRow' not in classes:
            continue

        tds = tr.find_all('td', recursive=False)
        if not tds:
            continue

        # Разворачиваем colspan → плоский список ячеек (тексты + ссылки)
        flat_cells = []
        flat_tds = []
        for td in tds:
            try:
                colspan = int(td.get('colspan', 1) or 1)
            except (TypeError, ValueError):
                colspan = 1
            text = td.get_text(' ', strip=True)
            for _ in range(colspan):
                flat_cells.append(text)
                flat_tds.append(td)

        # Заполняем поля по карте
        data = {
            'item1': '', 'item2': '',
            'item1_guid': '', 'item2_guid': '',
            'item1_layer': '', 'item2_layer': '',
            'item1_path': '', 'item2_path': '',
            'item1_name': '', 'item2_name': '',
            'item1_type': '', 'item2_type': '',
            'item1_grs_bore': '', 'item2_grs_bore': '',
            'item1_grs_desc': '', 'item2_grs_desc': '',
            'item1_grs_sequ': '', 'item2_grs_sequ': '',
            'status': '', 'distance': '', 'grid_location': '',
            'clash_point': '', 'clash_name': '', 'image': '',
            'priority': '',
        }

        for idx, val in enumerate(flat_cells):
            field = col_map.get(idx)
            if not field:
                continue
            data[field] = val

        # Извлекаем GUID из "ID объекта: XXX"
        if data.get('item1_guid'):
            data['item1_guid'] = _extract_guid(data['item1_guid'])
        if data.get('item2_guid'):
            data['item2_guid'] = _extract_guid(data['item2_guid'])

        # Имя элемента 1: если есть item1_name — используем его, иначе имя конфликта
        data['item1'] = data.get('item1_name') or data.get('clash_name', '')
        data['item2'] = data.get('item2_name', '')

        # Картинка — из первой ячейки
        first_td = tds[0] if tds else None
        if first_td is not None:
            img = first_td.find('img')
            if img and img.get('src'):
                src = img['src']
                data['image'] = src.replace('\\', '/').split('/')[-1].strip()

        # SwitchBack
        switchback_url = _find_switchback(tr)
        if not switchback_url and (data['item1_guid'] or data['item2_guid']):
            switchback_url = _build_switchback_url(data['item1_guid'], data['item2_guid'])
        data['switchback_url'] = switchback_url

        rows.append(data)

    if not rows:
        return []
    return [{'name': test_name, 'rows': rows}]


def _extract_guid(text):
    """Из 'ID объекта: 3oumIv2nvDt8GPkmcTbzbn' вытаскивает GUID."""
    if not text:
        return ''
    m = re.search(r'(?:ID объекта|Object ID)[:\s]*([A-Za-z0-9_\-$]+)', text)
    if m:
        return m.group(1)
    stripped = text.strip()
    if re.match(r'^[A-Za-z0-9_\-$]{20,24}$', stripped):
        return stripped
    return ''


def _find_switchback(tr):
    """Ищет nnw:// ссылку в строке таблицы."""
    # 1. Явные nnw:// ссылки
    for a in tr.find_all('a', href=True):
        href = a['href']
        if 'nnw://' in href.lower() or 'switchback' in href.lower():
            return href

    # 2. Ищем в onclick / data-атрибутах
    for td in tr.find_all('td'):
        for attr in ['onclick', 'data-clash', 'data-href']:
            val = td.get(attr, '')
            if 'nnw://' in str(val).lower():
                return str(val)

    return ''


def _build_switchback_url(guid1, guid2):
    """Строит nnw:// ссылку из GUID элементов."""
    if not guid1 and not guid2:
        return ''
    parts = []
    if guid1:
        parts.append(f'guid={guid1}')
    if guid2:
        parts.append(f'guid={guid2}')
    return 'nnw://select?' + '&'.join(parts)


# ==================== XML ====================

def parse_xml(file_path):
    try:
        tree = ET.parse(file_path)
    except ET.ParseError:
        with open(file_path, 'rb') as f:
            data = f.read()
        data = re.sub(rb'\sxmlns(:\w+)?="[^"]+"', b'', data)
        data = re.sub(rb'<(/?)\w+:', rb'<\1', data)
        root = ET.fromstring(data)
        tree = ET.ElementTree(root)

    root = tree.getroot()
    tests = []
    test_nodes = list(root.iter('batchtest')) or list(root.iter('clashtest')) or list(root.iter('test'))
    clash_tags = ['clashresult', 'clash', 'result']

    if test_nodes:
        for i, tnode in enumerate(test_nodes):
            name = tnode.attrib.get('name') or f'Тест {i + 1}'
            rows = []
            for tag in clash_tags:
                for c in tnode.iter(tag):
                    row = _extract_clash_xml(c)
                    if row:
                        rows.append(row)
            if rows:
                tests.append({'name': name, 'rows': rows})
    else:
        rows = []
        for tag in clash_tags:
            for c in root.iter(tag):
                row = _extract_clash_xml(c)
                if row:
                    rows.append(row)
        if rows:
            tests.append({'name': 'Все коллизии', 'rows': rows})
    return tests


def _extract_clash_xml(node):
    row = {
        'item1': '', 'item2': '', 'status': '', 'distance': '',
        'grid_location': '', 'clash_point': '', 'guid1': '', 'guid2': '',
        'switchback_url': '',
        'item1_layer': '', 'item1_path': '', 'item1_type': '',
        'item2_layer': '', 'item2_path': '', 'item2_type': '',
        'image': '',
    }
    for child in node.iter():
        tag = child.tag.lower() if isinstance(child.tag, str) else ''
        text = (child.text or '').strip()
        if not text:
            continue
        if 'item' in tag and '1' in tag:
            row['item1'] = text
        elif 'item' in tag and '2' in tag:
            row['item2'] = text
        elif tag == 'status':
            row['status'] = text
        elif 'distance' in tag:
            row['distance'] = text
        elif 'grid' in tag:
            row['grid_location'] = text
        elif 'clashpoint' in tag or tag == 'point':
            row['clash_point'] = text
        elif 'guid' in tag:
            if '1' in child.attrib.get('item', ''):
                row['guid1'] = text
            elif '2' in child.attrib.get('item', ''):
                row['guid2'] = text
            elif not row['guid1']:
                row['guid1'] = text
            else:
                row['guid2'] = text
        elif tag in ('image', 'preview', 'thumbnail'):
            # Если в XML есть ссылка на превью — берём только имя файла
            row['image'] = text.replace('\\', '/').split('/')[-1].strip()

    if not row['item1'] and not row['item2']:
        return None

    # Для XML тоже пытаемся построить switchback
    if not row['switchback_url'] and (row['guid1'] or row['guid2']):
        row['switchback_url'] = _build_switchback_url(row['guid1'], row['guid2'])

    return row