from django.db import migrations, models
import pdf_scan.models


class Migration(migrations.Migration):

    dependencies = [
        ('pdf_scan', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='pdfscanjob',
            name='source_pdf',
            field=models.FileField(
                blank=True,
                upload_to=pdf_scan.models.source_pdf_upload_to,
                verbose_name='Исходный PDF',
            ),
        ),
    ]
