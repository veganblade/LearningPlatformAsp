# Сделано Django 4.2.30, 31.08.2026

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import pdf_scan.models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='PdfScanJob',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('source_pdf', models.FileField(upload_to=pdf_scan.models.source_pdf_upload_to, verbose_name='Исходный PDF')),
                ('original_filename', models.CharField(max_length=255, verbose_name='Имя файла')),
                ('profile', models.CharField(choices=[('bhk', 'БХК'), ('dgp2', 'ДГП-2'), ('gpng', 'Графитек')], default='bhk', max_length=10, verbose_name='Профиль')),
                ('processing_mode', models.CharField(choices=[('docs', 'Таблицы'), ('iso', 'Изометрические чертежи')], default='docs', max_length=10, verbose_name='Режим обработки')),
                ('output_mode', models.CharField(choices=[('excel_only', 'Excel'), ('pdf_only', 'PDF'), ('both', 'Excel и PDF')], default='both', max_length=20, verbose_name='Результат')),
                ('status', models.CharField(choices=[('queued', 'В очереди'), ('running', 'Обрабатывается'), ('done', 'Готово'), ('failed', 'Ошибка'), ('cancelled', 'Отменено')], default='queued', max_length=20, verbose_name='Статус')),
                ('progress', models.PositiveSmallIntegerField(default=0, verbose_name='Прогресс (%)')),
                ('log_text', models.TextField(blank=True, verbose_name='Лог')),
                ('excel_path', models.CharField(blank=True, max_length=500, verbose_name='Путь к Excel')),
                ('highlighted_pdf_path', models.CharField(blank=True, max_length=500, verbose_name='Путь к подсвеченному PDF')),
                ('error_message', models.TextField(blank=True, verbose_name='Сообщение об ошибке')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Создано')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Обновлено')),
                ('started_at', models.DateTimeField(blank=True, null=True, verbose_name='Начало')),
                ('finished_at', models.DateTimeField(blank=True, null=True, verbose_name='Окончание')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='pdf_scan_jobs', to=settings.AUTH_USER_MODEL, verbose_name='Пользователь')),
            ],
            options={
                'verbose_name': 'Задание PDF SCAN',
                'verbose_name_plural': 'Задания PDF SCAN',
                'ordering': ['-created_at'],
            },
        ),
    ]
