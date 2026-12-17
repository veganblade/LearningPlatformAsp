from django import forms
from .models import ClashJob, ClashFilterRule


class ClashUploadForm(forms.ModelForm):
    class Meta:
        model = ClashJob
        fields = ['file']
        widgets = {
            'file': forms.ClearableFileInput(attrs={
                'accept': '.html,.htm,.xml,.zip',
                'class': 'clash-file-input',
            })
        }

    def clean_file(self):
        f = self.cleaned_data['file']
        name = f.name.lower()
        allowed = ('.html', '.htm', '.xml', '.zip')
        if not name.endswith(allowed):
            raise forms.ValidationError('Поддерживаются только HTML, XML и ZIP-архивы.')
        if f.size > 2 * 1024 * 1024 * 1024:
            raise forms.ValidationError('Файл слишком большой (макс. 2 ГБ).')
        return f


class ClashFilterRuleForm(forms.ModelForm):
    class Meta:
        model = ClashFilterRule
        fields = [
            'name', 'disc1_contains', 'disc2_contains',
            'condition', 'tolerance_mm', 'action',
            'priority', 'is_active',
        ]
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Например: SS-KM × CI-AR',
            }),
            'disc1_contains': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Например: SS-KM',
            }),
            'disc2_contains': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Например: CI-AR',
            }),
            'condition': forms.Select(attrs={'class': 'form-input'}),
            'tolerance_mm': forms.NumberInput(attrs={
                'class': 'form-input',
                'placeholder': 'Например: 2',
                'min': 0,
            }),
            'action': forms.Select(attrs={'class': 'form-input'}),
            'priority': forms.NumberInput(attrs={
                'class': 'form-input',
                'min': 1,
                'max': 3,
            }),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-checkbox'}),
        }
        labels = {
            'name': 'Название правила',
            'disc1_contains': 'Элемент 1 содержит',
            'disc2_contains': 'Элемент 2 содержит',
            'condition': 'Условие срабатывания',
            'tolerance_mm': 'Допуск (мм)',
            'action': 'Действие',
            'priority': 'Приоритет',
            'is_active': 'Активно',
        }

    def clean(self):
        cleaned = super().clean()
        condition = cleaned.get('condition')
        tolerance = cleaned.get('tolerance_mm')

        if condition in ('distance_lte', 'distance_gt') and tolerance is None:
            raise forms.ValidationError({
                'tolerance_mm': 'Для этого условия нужно указать допуск в мм.'
            })

        if condition == 'always':
            cleaned['tolerance_mm'] = None

        return cleaned