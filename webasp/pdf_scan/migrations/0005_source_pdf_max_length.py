import pdf_scan.models
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('pdf_scan', '0004_worker_isolation'),
    ]

    operations = [
        migrations.AlterField(
            model_name='pdfscanjob',
            name='source_pdf',
            field=models.FileField(
                blank=True,
                max_length=500,
                upload_to=pdf_scan.models.source_pdf_upload_to,
                verbose_name='Исходный PDF',
            ),
        ),
    ]
