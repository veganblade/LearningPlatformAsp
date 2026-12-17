from django.contrib import admin

from .models import PdfScanJob, WorkerToken


@admin.register(PdfScanJob)
class PdfScanJobAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'original_filename', 'user', 'status', 'progress',
        'retry_count', 'created_at',
    )
    list_filter = ('status', 'profile')
    search_fields = ('original_filename',)
    readonly_fields = ('created_at', 'updated_at', 'finished_at', 'log_text', 'claim_token')
    fieldsets = (
        (None, {
            'fields': (
                'user', 'source_pdf', 'original_filename',
                'profile', 'processing_mode', 'output_mode',
                'status', 'progress', 'excel_file', 'result_pdf',
            ),
        }),
        ('Для экрана', {
            'fields': ('error_message',),
        }),
        ('Подробный лог', {
            'fields': ('log_text',),
        }),
        ('Воркер (lease/retry)', {
            'fields': ('claim_token', 'retry_count'),
        }),
        ('Даты', {
            'fields': ('created_at', 'updated_at', 'finished_at'),
        }),
    )


@admin.register(WorkerToken)
class WorkerTokenAdmin(admin.ModelAdmin):
    # Сырой токен здесь не показывается и не редактируется — только хэш.
    # Выпуск нового токена — через management command issue_worker_token
    # (сырой текст показывается один раз, в консоли).
    list_display = ('id', 'user', 'label', 'revoked', 'created_at', 'last_used_at')
    list_filter = ('revoked',)
    search_fields = ('label', 'user__username')
    readonly_fields = ('token_hash', 'created_at', 'last_used_at')
    fields = ('user', 'label', 'revoked', 'token_hash', 'created_at', 'last_used_at')
