import pdf_scan.models
from django.db import migrations, models


def _column_names(schema_editor, table):
    with schema_editor.connection.cursor() as cursor:
        desc = schema_editor.connection.introspection.get_table_description(cursor, table)
    return {col.name for col in desc}


def apply_result_files(apps, schema_editor):
    table = 'pdf_scan_pdfscanjob'
    cols = _column_names(schema_editor, table)
    qn = schema_editor.quote_name
    for name in ('excel_path', 'highlighted_pdf_path', 'started_at'):
        if name in cols:
            schema_editor.execute('ALTER TABLE %s DROP COLUMN %s' % (qn(table), qn(name)))
    cols = _column_names(schema_editor, table)
    empty = schema_editor.quote_value('')
    for name in ('excel_file', 'result_pdf'):
        if name not in cols:
            schema_editor.execute(
                'ALTER TABLE %s ADD COLUMN %s varchar(500) DEFAULT %s' % (
                    qn(table), qn(name), empty,
                )
            )


class Migration(migrations.Migration):

    dependencies = [
        ('pdf_scan', '0005_source_pdf_max_length'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(apply_result_files, migrations.RunPython.noop),
            ],
            state_operations=[
                migrations.RemoveField(
                    model_name='pdfscanjob',
                    name='excel_path',
                ),
                migrations.RemoveField(
                    model_name='pdfscanjob',
                    name='highlighted_pdf_path',
                ),
                migrations.RemoveField(
                    model_name='pdfscanjob',
                    name='started_at',
                ),
                migrations.AddField(
                    model_name='pdfscanjob',
                    name='excel_file',
                    field=models.FileField(
                        blank=True,
                        max_length=500,
                        upload_to=pdf_scan.models.source_pdf_upload_to,
                        verbose_name='Excel',
                    ),
                ),
                migrations.AddField(
                    model_name='pdfscanjob',
                    name='result_pdf',
                    field=models.FileField(
                        blank=True,
                        max_length=500,
                        upload_to=pdf_scan.models.source_pdf_upload_to,
                        verbose_name='PDF с подсветкой',
                    ),
                ),
            ],
        ),
    ]
