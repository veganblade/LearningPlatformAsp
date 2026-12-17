import os

from django import forms
from django.conf import settings
from .share_paths import SharePathError, parse_path_lines, resolve_share_path

from .models import PdfScanJob


class PdfScanUploadForm(forms.Form):
    pdf_paths = forms.CharField(
        label='Пути к PDF',
        required=False,
        widget=forms.Textarea(attrs={
            'rows': 8,
            'class': 'paths-box',
            'spellcheck': 'false',
            'placeholder': r'\\files-vm.asp-aqua.local\Shared\папка\файл.pdf',
        }),
    )
    profile = forms.ChoiceField(
        label='Профиль проекта',
        choices=PdfScanJob.PROFILES,
        widget=forms.RadioSelect,
        initial='bhk',
    )
    processing_mode = forms.ChoiceField(
        label='Режим обработки',
        choices=PdfScanJob.MODES,
        widget=forms.RadioSelect,
        initial='docs',
    )
    output_mode = forms.ChoiceField(
        label='Что сохранить',
        choices=PdfScanJob.OUTPUTS,
        widget=forms.RadioSelect,
        initial='both',
    )

    def __init__(self, *args, uploaded_files=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.uploaded_files = list(uploaded_files or [])

    def clean(self):
        data = super().clean()
        mode = (self.data.get('source_mode') or 'upload').strip()
        limit = settings.MAX_PDF_UPLOAD_SIZE
        cap = limit // (1024 * 1024)
        ok = []
        share_files = []

        if mode != 'share':
            for f in self.uploaded_files:
                name = os.path.basename(f.name)
                if not name.lower().endswith('.pdf'):
                    self.add_error(None, '«%s» — не PDF.' % name)
                    continue
                if f.size > limit:
                    self.add_error(None, '«%s» больше %s МБ.' % (name, cap))
                    continue
                ok.append(f)
        else:
            lines = parse_path_lines(data.get('pdf_paths') or '')
            if not lines:
                self.add_error(None, 'Вставьте хотя бы один путь к PDF.')
                return data
            for line in lines:
                try:
                    share_files.append(resolve_share_path(line, settings.PDF_SCAN_SHARE_MAP, limit))
                except SharePathError as exc:
                    self.add_error(None, str(exc))

        if not ok and not share_files:
            if not self.errors:
                self.add_error(None, 'Нужен хотя бы один PDF.')
            return data

        if not self.errors:
            data['pdf_files'] = ok
            data['pdf_share_paths'] = share_files
        return data
