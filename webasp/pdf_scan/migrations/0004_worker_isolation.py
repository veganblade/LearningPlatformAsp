import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('pdf_scan', '0003_job_files_queue_index'),
    ]

    operations = [
        migrations.AddField(
            model_name='pdfscanjob',
            name='claim_token',
            field=models.CharField(
                blank=True, default='', max_length=64,
                verbose_name='Токен текущей попытки обработки',
            ),
        ),
        migrations.AddField(
            model_name='pdfscanjob',
            name='retry_count',
            field=models.PositiveSmallIntegerField(default=0, verbose_name='Число автоповторов'),
        ),
        migrations.CreateModel(
            name='WorkerToken',
            fields=[
                ('id', models.BigAutoField(
                    auto_created=True, primary_key=True, serialize=False, verbose_name='ID',
                )),
                ('token_hash', models.CharField(editable=False, max_length=64, unique=True)),
                ('label', models.CharField(blank=True, max_length=100, verbose_name='Метка')),
                ('revoked', models.BooleanField(default=False, verbose_name='Отозван')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Выпущен')),
                ('last_used_at', models.DateTimeField(
                    blank=True, null=True, verbose_name='Последнее использование',
                )),
                ('user', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='pdf_scan_worker_tokens',
                    to=settings.AUTH_USER_MODEL,
                    verbose_name='Пользователь',
                )),
            ],
            options={
                'verbose_name': 'Токен воркера',
                'verbose_name_plural': 'Токены воркеров',
            },
        ),
    ]
