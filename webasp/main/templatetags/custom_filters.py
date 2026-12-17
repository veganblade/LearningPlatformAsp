# main/templatetags/custom_filters.py
from django import template

register = template.Library()

# Ваш старый тег, если он был (например, server_static)
@register.simple_tag
def server_static(path):
    base_url = "//files-nk-vm.nk.asp-aqua.local/edu-nk-lxc$/AspLearning/static/"
    return f"{base_url}{path}"

# Новый фильтр
@register.filter
def split_by_comma(value):
    if value:
        return [tag.strip() for tag in value.split(',') if tag.strip()]
    return []

@register.filter
def file_type_icon(file_type):
    """Возвращает путь к иконке для типа файла"""
    icons = {
        'pdf': 'PDF_card.png',
        'doc': 'WORD_card.png',
        'docx': 'WORD_card.png',
        'xls': 'EXCEL_card.png',
        'xlsx': 'EXCEL_card.png',
        'ppt': 'PPTX_card.png',
        'pptx': 'PPTX_card.png',
        'video': 'VIDEO_card.png',
        'image': 'PNG_card.png',
        'archive': 'archive.png',
    }
    filename = icons.get(file_type, 'default.png')
    return f'main/img/filetypes/{filename}'

@register.filter
def get_item(dictionary, key):
    return dictionary.get(key, 0)