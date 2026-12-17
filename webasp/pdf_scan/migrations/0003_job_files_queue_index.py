from django.db import migrations, models
import pdf_scan.models


class Migration(migrations.Migration):

    dependencies = [
        ('pdf_scan', '0002_pdfscanjob_source_pdf_blank'),
    ]

    operations = [
        migrations.AddIndex(
            model_name='pdfscanjob',
            index=models.Index(fields=['status', 'created_at'], name='pdfscanjob_queue'),
        ),
    ]
