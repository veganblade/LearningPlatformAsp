# your_app/templatetags/custom_tags.py
from django import template

register = template.Library()

@register.simple_tag
def server_static(path):
    """Тег для внешнего сервера статики"""
    base_url = "//files-nk-vm.nk.asp-aqua.local/edu-nk-lxc$/AspLearning/static/"
    return f"{base_url}{path}"