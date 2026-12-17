import json
import os
import re
import tempfile
import zipfile
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import openpyxl
from django.contrib.auth import get_user_model
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from pdf_scan.access import private_tag_check_allowed
from pdf_scan.tag_check import (
    TagCheckError, _parse_private_csv_rows, _sharepoint_download_url,
    _tags_csv_first_column_skip_header_row,
    check_many, compare_class_and_element_type, export_private_tag_check,
    parse_class_library, private_export_filename, tags_from_3d_csv,
    tags_from_upload,
)
from pdf_scan.views import (
    _PRIVATE_ALL_HEADERS, _PRIVATE_ERR_HEADERS, _TAGS_HEADERS,
    _write_private_comments_workbook, enrich_private_export_row,
    enrich_private_export_rows, merge_excel_sources, translate_error_to_english,
)
from pdf_scan.forms import PdfScanUploadForm
from pdf_scan.models import PdfScanJob, WorkerToken
from pdf_scan.share_paths import SharePathError, parse_path_lines, resolve_share_path


class ScanJobTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        media = override_settings(MEDIA_ROOT=self.media.name)
        media.enable()
        self.addCleanup(media.disable)
        self.user = User.objects.create_user('ann', password='secret12')
        self.other = User.objects.create_user('bob', password='secret12')

    def _pdf(self, name='sheet.pdf'):
        return SimpleUploadedFile(name, b'%PDF-1.4\n%', content_type='application/pdf')

    def test_enqueue_puts_file_under_user_and_pk(self):
        job = PdfScanJob.enqueue(self.user, self._pdf(), 'bhk', 'docs', 'both')
        expected = 'pdf_scan/%s/%s/' % (self.user.pk, job.pk)
        self.assertTrue(job.source_pdf.name.startswith(expected))
        self.assertEqual(job.original_filename, 'sheet.pdf')
        self.assertEqual(job.status, 'queued')

    def test_download_someone_elses_job_is_404(self):
        job = PdfScanJob.enqueue(self.user, self._pdf(), 'bhk', 'docs', 'excel_only')
        self.client.force_login(self.other)
        url = reverse('pdf_scan:scan_download', args=[job.pk, 'excel'])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_zip_only_for_both_mode(self):
        job = PdfScanJob.enqueue(self.user, self._pdf(), 'bhk', 'docs', 'excel_only')
        self.client.force_login(self.user)
        url = reverse('pdf_scan:scan_download', args=[job.pk, 'zip'])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_bundle_zip_without_selection_stays_on_list(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('pdf_scan:scan_list'), {'do': 'zip'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('pdf_scan:scan_list'))


class ExcelMergeTests(SimpleTestCase):
    def _mini_xlsx(self, tag_value):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Tags'
        ws.append(list(_TAGS_HEADERS))
        ws.append(['a.pdf', tag_value, 1, 1, 'SUB_1', 'hard', '', 'RU', 'Нет', 'ЛОЖЬ'])
        buf = BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def test_merge_two_files(self):
        merged = merge_excel_sources([self._mini_xlsx('T1'), self._mini_xlsx('T2')])
        wb = openpyxl.load_workbook(BytesIO(merged), read_only=False, data_only=True)
        rows = list(wb['Tags'].iter_rows(values_only=True))
        self.assertEqual(rows[0], tuple(_TAGS_HEADERS))
        self.assertEqual(len(rows), 3)
        header_fill = wb['Tags']['A1'].fill.start_color.rgb
        self.assertTrue(header_fill and header_fill.endswith('366092'))
        wb.close()


class BundleZipTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        media = override_settings(MEDIA_ROOT=self.media.name)
        media.enable()
        self.addCleanup(media.disable)
        self.user = User.objects.create_user('ann', password='secret12')

    def _pdf(self, name='sheet.pdf'):
        return SimpleUploadedFile(name, b'%PDF-1.4\n%', content_type='application/pdf')

    def _tags_xlsx(self, tag):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Tags'
        ws.append(list(_TAGS_HEADERS))
        ws.append(['f.pdf', tag, 1, 1, 'SUB_1', 'hard', '', 'RU', 'Нет', 'ЛОЖЬ'])
        buf = BytesIO()
        wb.save(buf)
        return SimpleUploadedFile(
            'tags.xlsx',
            buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )

    def _done_job(self, filename, output_mode, with_pdf=False):
        job = PdfScanJob.enqueue(self.user, self._pdf(filename), 'bhk', 'docs', output_mode)
        job.status = 'done'
        job.excel_file.save('r.xlsx', self._tags_xlsx(filename), save=False)
        if with_pdf:
            job.result_pdf.save(
                'h.pdf',
                SimpleUploadedFile('h.pdf', b'%PDF-1.4\n%', content_type='application/pdf'),
                save=False,
            )
        job.save()
        return job

    def test_bundle_two_excel_only_includes_combined(self):
        j1 = self._done_job('one.pdf', 'excel_only')
        j2 = self._done_job('two.pdf', 'excel_only')
        self.client.force_login(self.user)
        response = self.client.post(reverse('pdf_scan:scan_list'), {
            'do': 'zip',
            'pk': [str(j1.pk), str(j2.pk)],
        })
        self.assertEqual(response.status_code, 200)
        names = zipfile.ZipFile(BytesIO(response.content)).namelist()
        combined = [n for n in names if n.startswith('сводка_результатов_') and n.endswith('.xlsx')]
        self.assertEqual(len(combined), 1)

    def test_bundle_two_both_mode_includes_combined(self):
        j1 = self._done_job('one.pdf', 'both', with_pdf=True)
        j2 = self._done_job('two.pdf', 'both', with_pdf=True)
        self.client.force_login(self.user)
        response = self.client.post(reverse('pdf_scan:scan_list'), {
            'do': 'zip',
            'pk': [str(j1.pk), str(j2.pk)],
        })
        self.assertEqual(response.status_code, 200)
        names = zipfile.ZipFile(BytesIO(response.content)).namelist()
        combined = [n for n in names if n.startswith('сводка_результатов_') and n.endswith('.xlsx')]
        self.assertEqual(len(combined), 1)
        self.assertTrue(any(n.endswith('_tags.xlsx') for n in names))
        self.assertTrue(any(n.endswith('_highlighted.pdf') for n in names))


DISPATCHER_TOKEN = 'dispatcher-token-for-tests'


@override_settings(PDF_SCAN_DISPATCHER_TOKEN=DISPATCHER_TOKEN)
class WorkerApiTests(TestCase):
    """Изоляция очередей по личным WorkerToken"""

    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        media = override_settings(MEDIA_ROOT=self.media.name)
        media.enable()
        self.addCleanup(media.disable)
        self.ann = User.objects.create_user('ann', password='secret12')
        self.bob = User.objects.create_user('bob', password='secret12')
        self.ann_token_obj, self.ann_raw_token = WorkerToken.issue(self.ann, label='ann-vm')
        self.bob_token_obj, self.bob_raw_token = WorkerToken.issue(self.bob, label='bob-vm')

    def _pdf(self, name='sheet.pdf'):
        return SimpleUploadedFile(name, b'%PDF-1.4\n%', content_type='application/pdf')

    def _auth(self, raw_token):
        return {'HTTP_AUTHORIZATION': 'Bearer %s' % raw_token}

    def test_claim_without_bearer_is_403(self):
        response = self.client.post(reverse('pdf_scan:worker_claim'))
        self.assertEqual(response.status_code, 403)

    def test_claim_with_wrong_token_is_403(self):
        response = self.client.post(reverse('pdf_scan:worker_claim'), **self._auth('garbage'))
        self.assertEqual(response.status_code, 403)

    def test_claim_with_worker_token_only_sees_own_jobs(self):
        PdfScanJob.enqueue(self.bob, self._pdf(), 'bhk', 'docs', 'both')
        # у ann своих queued job нет — её токен не должен видеть job боба
        response = self.client.post(reverse('pdf_scan:worker_claim'), **self._auth(self.ann_raw_token))
        self.assertEqual(response.status_code, 204)

        ann_job = PdfScanJob.enqueue(self.ann, self._pdf(), 'bhk', 'docs', 'both')
        response = self.client.post(reverse('pdf_scan:worker_claim'), **self._auth(self.ann_raw_token))
        self.assertEqual(response.status_code, 200)
        payload = response.json()['job']
        self.assertEqual(payload['id'], ann_job.pk)
        self.assertTrue(payload['claim_token'])

        ann_job.refresh_from_db()
        self.assertEqual(ann_job.status, 'running')
        self.assertEqual(ann_job.claim_token, payload['claim_token'])

    def test_progress_rejects_stale_claim_token(self):
        job = PdfScanJob.enqueue(self.ann, self._pdf(), 'bhk', 'docs', 'both')
        claim_resp = self.client.post(reverse('pdf_scan:worker_claim'), **self._auth(self.ann_raw_token))
        real_token = claim_resp.json()['job']['claim_token']

        url = reverse('pdf_scan:worker_progress', args=[job.pk])
        # "воскресший" воркер шлёт progress со старым (неверным) токеном
        response = self.client.post(
            url,
            data=json.dumps({'progress': 50, 'claim_token': 'wrong-token'}),
            content_type='application/json',
            **self._auth(self.ann_raw_token),
        )
        self.assertEqual(response.status_code, 409)

        # с правильным токеном — проходит
        response = self.client.post(
            url,
            data=json.dumps({'progress': 50, 'claim_token': real_token}),
            content_type='application/json',
            **self._auth(self.ann_raw_token),
        )
        self.assertEqual(response.status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.progress, 50)

    def test_cannot_touch_someone_elses_job_with_own_token(self):
        job = PdfScanJob.enqueue(self.bob, self._pdf(), 'bhk', 'docs', 'both')
        claim_resp = self.client.post(reverse('pdf_scan:worker_claim'), **self._auth(self.bob_raw_token))
        token = claim_resp.json()['job']['claim_token']

        url = reverse('pdf_scan:worker_progress', args=[job.pk])
        response = self.client.post(
            url,
            data=json.dumps({'progress': 10, 'claim_token': token}),
            content_type='application/json',
            **self._auth(self.ann_raw_token),  # чужой токен
        )
        self.assertEqual(response.status_code, 404)

    def test_complete_marks_done_and_clears_claim_token(self):
        job = PdfScanJob.enqueue(self.ann, self._pdf(), 'bhk', 'docs', 'excel_only')
        claim_resp = self.client.post(reverse('pdf_scan:worker_claim'), **self._auth(self.ann_raw_token))
        token = claim_resp.json()['job']['claim_token']

        url = reverse('pdf_scan:worker_complete', args=[job.pk])
        response = self.client.post(
            url,
            {
                'status': 'done',
                'claim_token': token,
                'error_message': '',
                'excel': SimpleUploadedFile('r.xlsx', b'x', content_type='application/vnd.ms-excel'),
            },
            **self._auth(self.ann_raw_token),
        )
        self.assertEqual(response.status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.status, 'done')
        self.assertEqual(job.progress, 100)
        self.assertEqual(job.claim_token, '')
        self.assertTrue(job.excel_file)

    def test_source_requires_matching_ct_query_param(self):
        job = PdfScanJob.enqueue(self.ann, self._pdf(), 'bhk', 'docs', 'both')
        claim_resp = self.client.post(reverse('pdf_scan:worker_claim'), **self._auth(self.ann_raw_token))
        url = reverse('pdf_scan:worker_source', args=[job.pk])

        response = self.client.get(url, **self._auth(self.ann_raw_token))
        self.assertEqual(response.status_code, 403)  # без ?ct=

        token = claim_resp.json()['job']['claim_token']
        response = self.client.get(url + '?ct=%s' % token, **self._auth(self.ann_raw_token))
        self.assertEqual(response.status_code, 200)

    def test_queue_summary_requires_dispatcher_token(self):
        url = reverse('pdf_scan:worker_queue_summary')
        response = self.client.get(url, **self._auth(self.ann_raw_token))
        self.assertEqual(response.status_code, 403)  # токен воркера — не диспетчерский

        response = self.client.get(url, **self._auth(DISPATCHER_TOKEN))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['users'], [])

    def test_queue_summary_aggregates_per_user(self):
        PdfScanJob.enqueue(self.ann, self._pdf(), 'bhk', 'docs', 'both')
        PdfScanJob.enqueue(self.ann, self._pdf('two.pdf'), 'bhk', 'docs', 'both')
        PdfScanJob.enqueue(self.bob, self._pdf('three.pdf'), 'bhk', 'docs', 'both')

        response = self.client.get(reverse('pdf_scan:worker_queue_summary'), **self._auth(DISPATCHER_TOKEN))
        self.assertEqual(response.status_code, 200)
        rows = {row['user_id']: row['queued'] for row in response.json()['users']}
        self.assertEqual(rows[self.ann.pk], 2)
        self.assertEqual(rows[self.bob.pk], 1)


class CleanupStaleRunningTests(TestCase):
    """cleanup_stale_running — возврат в очередь заданий, зависших в running."""

    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        media = override_settings(MEDIA_ROOT=self.media.name)
        media.enable()
        self.addCleanup(media.disable)
        self.user = User.objects.create_user('ann', password='secret12')

    def _pdf(self, name='sheet.pdf'):
        return SimpleUploadedFile(name, b'%PDF-1.4\n%', content_type='application/pdf')

    def _stale_running_job(self, retry_count=0):
        job = PdfScanJob.enqueue(self.user, self._pdf(), 'bhk', 'docs', 'both')
        job.status = 'running'
        job.claim_token = 'some-token'
        job.retry_count = retry_count
        job.save()
        # updated_at имеет auto_now=True — обходим через queryset.update()
        stale_at = timezone.now() - timedelta(minutes=61)
        PdfScanJob.objects.filter(pk=job.pk).update(updated_at=stale_at)
        job.refresh_from_db()
        return job

    def test_fresh_running_job_is_untouched(self):
        job = PdfScanJob.enqueue(self.user, self._pdf(), 'bhk', 'docs', 'both')
        job.status = 'running'
        job.claim_token = 'tok'
        job.save()
        call_command('cleanup_stale_running')
        job.refresh_from_db()
        self.assertEqual(job.status, 'running')
        self.assertEqual(job.claim_token, 'tok')

    @override_settings(PDF_SCAN_STALE_RUNNING_MINUTES=30, PDF_SCAN_MAX_AUTO_RETRIES=2)
    def test_stale_job_within_retry_budget_goes_back_to_queued(self):
        job = self._stale_running_job(retry_count=0)
        call_command('cleanup_stale_running')
        job.refresh_from_db()
        self.assertEqual(job.status, 'queued')
        self.assertEqual(job.retry_count, 1)
        self.assertEqual(job.claim_token, '')
        self.assertEqual(job.progress, 0)

    @override_settings(PDF_SCAN_STALE_RUNNING_MINUTES=30, PDF_SCAN_MAX_AUTO_RETRIES=2)
    def test_stale_job_over_retry_budget_goes_to_failed(self):
        job = self._stale_running_job(retry_count=2)
        call_command('cleanup_stale_running')
        job.refresh_from_db()
        self.assertEqual(job.status, 'failed')
        self.assertTrue(job.error_message)

    @override_settings(PDF_SCAN_STALE_RUNNING_MINUTES=30, PDF_SCAN_MAX_AUTO_RETRIES=2)
    def test_dry_run_does_not_change_anything(self):
        job = self._stale_running_job(retry_count=0)
        call_command('cleanup_stale_running', '--dry-run')
        job.refresh_from_db()
        self.assertEqual(job.status, 'running')

    @override_settings(PDF_SCAN_STALE_RUNNING_MINUTES=30, PDF_SCAN_MAX_AUTO_RETRIES=2)
    def test_job_without_source_file_goes_straight_to_failed(self):
        job = self._stale_running_job(retry_count=0)
        job.source_pdf.delete(save=False)
        job.source_pdf = ''
        job.save()
        PdfScanJob.objects.filter(pk=job.pk).update(updated_at=timezone.now() - timedelta(minutes=61))
        call_command('cleanup_stale_running')
        job.refresh_from_db()
        self.assertEqual(job.status, 'failed')


class SharePathTests(SimpleTestCase):
    UNC = r'\\files-vm.asp-aqua.local\Shared'

    def _map(self, tmp):
        return [(self.UNC, tmp)]

    def test_parse_skips_blank_and_quotes(self):
        text = '  \n"%s\\a.pdf"\n  \n%s\\a.pdf\n' % (self.UNC, self.UNC)
        lines = parse_path_lines(text)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith('a.pdf'))

    def test_maps_unc_to_local_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / 'doc.pdf'
            pdf.write_bytes(b'%PDF-1.4\n%')
            real = resolve_share_path(
                r'%s\doc.pdf' % self.UNC,
                self._map(tmp),
                20 * 1024 * 1024,
            )
            self.assertEqual(real, pdf.resolve())

    def test_rejects_path_outside_share(self):
        with tempfile.TemporaryDirectory() as tmp:
            outside = Path(tmp).parent / 'secret.pdf'
            try:
                outside.write_bytes(b'%PDF-1.4\n%')
                with self.assertRaises(SharePathError):
                    resolve_share_path(
                        r'%s\..\secret.pdf' % self.UNC,
                        self._map(tmp),
                        20 * 1024 * 1024,
                    )
            finally:
                if outside.exists():
                    outside.unlink()

    def test_rejects_non_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            txt = Path(tmp) / 'notes.txt'
            txt.write_text('x', encoding='utf-8')
            with self.assertRaises(SharePathError):
                resolve_share_path(
                    r'%s\notes.txt' % self.UNC,
                    self._map(tmp),
                    20 * 1024 * 1024,
                )


class SharePathFormTests(TestCase):
    def setUp(self):
        self.share = tempfile.TemporaryDirectory()
        self.addCleanup(self.share.cleanup)
        self.pdf = Path(self.share.name) / 'from-share.pdf'
        self.pdf.write_bytes(b'%PDF-1.4\n%')
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        media = override_settings(
            MEDIA_ROOT=self.media.name,
            PDF_SCAN_SHARE_MAP=[(r'\\files-vm.asp-aqua.local\Shared', self.share.name)],
        )
        media.enable()
        self.addCleanup(media.disable)
        self.user = User.objects.create_user('ann', password='secret12')

    def test_form_accepts_unc_lines(self):
        form = PdfScanUploadForm({
            'pdf_paths': r'\\files-vm.asp-aqua.local\Shared\from-share.pdf',
            'profile': 'bhk',
            'processing_mode': 'docs',
            'output_mode': 'both',
        })
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['pdf_share_paths'], [self.pdf.resolve()])

    def test_enqueue_from_share_path(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('pdf_scan:scan_list'), {
            'pdf_paths': r'\\files-vm.asp-aqua.local\Shared\from-share.pdf',
            'profile': 'bhk',
            'processing_mode': 'docs',
            'output_mode': 'both',
        })
        self.assertEqual(response.status_code, 302)
        job = PdfScanJob.objects.get()
        self.assertEqual(job.original_filename, 'from-share.pdf')
        self.assertEqual(job.status, 'queued')
        self.assertTrue(job.source_pdf.name.endswith('from-share.pdf'))
        with job.source_pdf.open('rb') as fh:
            self.assertTrue(fh.read().startswith(b'%PDF'))


class TagCheckFileTests(SimpleTestCase):
    def test_txt_csv_xlsx_and_reject_xlsm(self):
        txt = SimpleUploadedFile('tags.txt', 'тег\nAA-1\n\nBB-2\n'.encode('utf-8'))
        tags, truncated, source = tags_from_upload(txt)
        self.assertEqual(tags, ['AA-1', 'BB-2'])
        self.assertFalse(truncated)
        self.assertEqual(source, 'tags')

        csv_file = SimpleUploadedFile('tags.csv', 'тег;note\nCC-1;x\n'.encode('utf-8'))
        tags, _truncated, source = tags_from_upload(csv_file)
        self.assertEqual(tags, ['CC-1'])
        self.assertEqual(source, 'tags')

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['tag'])
        ws.append(['DD-1'])
        buf = BytesIO()
        wb.save(buf)
        xlsx = SimpleUploadedFile('book.xlsx', buf.getvalue())
        tags, _truncated, source = tags_from_upload(xlsx)
        self.assertEqual(tags, ['DD-1'])
        self.assertEqual(source, 'book')

        with self.assertRaises(TagCheckError):
            tags_from_upload(SimpleUploadedFile('book.xlsm', b'PK'))

    def test_truncates_after_5000(self):
        body = '\n'.join('T%s' % i for i in range(5001))
        tags, truncated, _source = tags_from_upload(
            SimpleUploadedFile('many.txt', body.encode('utf-8')),
        )
        self.assertTrue(truncated)
        self.assertEqual(len(tags), 5000)
        self.assertEqual(tags[0], 'T0')


class TagCheckPageTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        media = override_settings(MEDIA_ROOT=self.media.name)
        media.enable()
        self.addCleanup(media.disable)
        UserModel = get_user_model()
        self.user = UserModel.objects.create_user(
            username='tagger',
            email='tagger@example.com',
            password='secret12',
        )
        self.other = UserModel.objects.create_user(
            username='other',
            email='other@example.com',
            password='secret12',
        )
        self.client.force_login(self.user)
        self.url = reverse('pdf_scan:tag_check')

    def _row(self, tag='12450-SS-001'):
        return {
            'tag_value': tag,
            'mask_id': 1,
            'mask_code': 'PIPE',
            'validation_status': 'hard',
            'errors': '',
            'soft_codes': ['PIPE (id=1)'],
            'hard_codes': ['PIPE (id=1)'],
            'hard_state': 'hit',
            'error_lines': [],
            'filename': 'Проверка тегов',
            'line_no': None,
            'found_in_engineering': False,
            'sharepoint_id': '',
        }

    def test_login_required(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response.url)

    def test_scan_prefs_api_updates_tag_check_profile(self):
        prefs_url = reverse('pdf_scan:api_scan_prefs')
        response = self.client.post(prefs_url, {'profile': 'gpng'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['profile_label'], 'Графитек')
        page = self.client.get(self.url)
        self.assertContains(page, 'Графитек')
        self.assertContains(page, 'id="tag-check-profile-label"')

    @patch('pdf_scan.views.check_many')
    def test_one_tag_then_excel_then_clear(self, check_many):
        check_many.return_value = ([self._row()], '')
        response = self.client.post(self.url, {'do': 'one', 'profile': 'bhk', 'tag': '12450-SS-001'})
        self.assertEqual(response.status_code, 302)
        self.assertNotIn('tag_check_result', self.client.session)
        page = self.client.get(response.url)
        self.assertContains(page, 'PIPE (id=1)')
        self.assertContains(page, '>HARD<')
        self.assertContains(page, 'Скачать Excel')
        check_many.assert_called_once_with('bhk', ['12450-SS-001'], 'Проверка тегов', False)

        token = response.url.rstrip('/').split('/')[-1]
        excel = self.client.get(reverse('pdf_scan:tag_check_excel', args=[token]))
        self.assertEqual(excel.status_code, 200)
        wb = openpyxl.load_workbook(BytesIO(b''.join(excel.streaming_content)))
        rows = list(wb['Tags'].iter_rows(values_only=True))
        self.assertEqual(rows[0], tuple(_TAGS_HEADERS))
        self.assertEqual(rows[1][1], '12450-SS-001')
        self.assertEqual(rows[1][5], 'hard')
        wb.close()

        self.client.force_login(self.other)
        self.assertEqual(self.client.get(response.url).status_code, 302)
        self.client.force_login(self.user)

        cleared = self.client.post(self.url, {
            'do': 'clear', 'profile': 'bhk', 'token': token,
        }, follow=True)
        self.assertNotContains(cleared, 'PIPE')
        self.assertNotContains(cleared, 'Скачать Excel')
        self.assertEqual(self.client.get(response.url).status_code, 302)

    @patch('pdf_scan.views.check_many')
    def test_file_and_xlsm(self, check_many):
        check_many.return_value = ([self._row('AA-1')], '')
        upload = SimpleUploadedFile('list.txt', b'AA-1\n')
        response = self.client.post(self.url, {
            'do': 'file',
            'profile': 'dgp2',
            'tag_file': upload,
        }, follow=True)
        self.assertContains(response, 'Проверено 1')
        self.assertEqual(check_many.call_args[0][0], 'dgp2')
        self.assertEqual(check_many.call_args[0][1], ['AA-1'])
        self.assertTrue(check_many.call_args[0][3])

        bad = SimpleUploadedFile('book.xlsm', b'PK')
        page = self.client.post(self.url, {
            'do': 'file',
            'profile': 'bhk',
            'tag_file': bad,
        }, follow=True)
        self.assertContains(page, '.xlsm')

    def test_private_hidden_without_allow_list(self):
        response = self.client.get(reverse('pdf_scan:tag_check_private'))
        self.assertRedirects(response, reverse('pdf_scan:scan_list'))
        queue = self.client.get(reverse('pdf_scan:scan_list'))
        self.assertNotContains(queue, 'Проверка тегов (private)')

    @override_settings(TAG_CHECK_PRIVATE_USERS=('tagger',))
    def test_private_tab_uses_network_csv(self):
        page = self.client.get(reverse('pdf_scan:tag_check_private'))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Проверка тегов (private)')
        self.assertContains(page, r'\\aveva-nk-vm2\Share\AVEVA\aveva_start\ADDONSE3D2.1\DLL_LIB\DLL_ENGINEERING\exportreport\grs\export\reporttagsAE.csv')
        self.assertContains(page, r'\\aveva-nk-vm2\Share\AVEVA\aveva_start\ADDONSE3D2.1\DLL_LIB\DLL_ENGINEERING\exportreport\grs\export\reporttags3D.csv')
        self.assertContains(page, '1. Библиотека классов')
        self.assertContains(page, r'\\aveva-nk-vm2\Share\AVEVA\aveva_start\ADDONSE3D2.1\DLL_LIB\DLL_ENGINEERING\exportreport\grs\fix')
        self.assertNotContains(page, '/mnt/aveva-grs')
        self.assertNotContains(page, 'tag_check_mode')
        self.assertContains(page, 'name="do" value="run"')
        self.assertContains(page, 'Графитек')
        self.assertNotContains(page, 'Очередь PDF».')
        queue = self.client.get(reverse('pdf_scan:scan_list'))
        self.assertContains(queue, 'Проверка тегов (private)')

    @override_settings(TAG_CHECK_PRIVATE_USERS=('tagger@example.com',))
    @patch('pdf_scan.views.class_library_from_settings', return_value={})
    @patch('pdf_scan.views.tags_from_3d_csv', return_value={'AA-1', 'BB-2'})
    @patch('pdf_scan.views.export_private_tag_check')
    @patch('pdf_scan.views.tags_from_private_csv')
    @patch('pdf_scan.views.check_many')
    def test_private_run_from_csv(self, check_many, tags_from_private_csv, export_private, tags_3d, class_library):
        tags_from_private_csv.return_value = (
            [{'tag_value': 'AA-1', 'class_name': 'Класс A'}, {'tag_value': 'BB-2', 'class_name': ''}],
            False,
            'reporttagsAE',
        )
        check_many.return_value = ([self._row('AA-1')], '')
        export_private.return_value = (
            r'\\aveva-nk-vm2\Share\fix\commentsASP_2026-10-12.xlsx',
            'commentsASP_2026-10-12.xlsx',
        )
        url = reverse('pdf_scan:tag_check_private')
        response = self.client.post(url, {'do': 'run', 'profile': 'bhk'})
        self.assertEqual(response.status_code, 302)
        page = self.client.get(response.url)
        self.assertContains(page, 'Проверено 1')
        self.assertContains(page, 'commentsASP_2026-10-12.xlsx')
        tags_from_private_csv.assert_called_once()
        check_many.assert_called_once_with(
            'gpng', ['AA-1', 'BB-2'], 'reporttagsAE', True,
        )
        export_private.assert_called_once()
        tags_3d.assert_called_once()
        class_library.assert_called_once()


class TagCheckPrivateCsvParseTests(TestCase):
    def test_skips_header_row(self):
        raw = b'TagName\nT-1\nT-2\n'
        tags = _tags_csv_first_column_skip_header_row(raw)
        self.assertEqual(tags, ['T-1', 'T-2'])

    def test_reads_class_name_column(self):
        raw = 'TagName;Наименование класса\nT-1;Насос\nT-2;\n'.encode('utf-8')
        entries = _parse_private_csv_rows(raw)
        self.assertEqual(entries, [
            {'tag_value': 'T-1', 'class_name': 'Насос', 'in_3d_present': None},
            {'tag_value': 'T-2', 'class_name': '', 'in_3d_present': None},
        ])

    def test_reads_in_3d_column_i(self):
        raw = (
            'Наименование;Наименование класса;Титул;Расположение в 3D;'
            'Наличие тега в 3D;Наличие тега в AE;Наличие тега в РД;Связано в 3D;'
            'Соответствие 3D–AE\n'
            'T-ok;Класс;;;;;;;✓\n'
            'T-bad;Класс;;;;;;;-\n'
        ).encode('utf-8')
        entries = _parse_private_csv_rows(raw)
        self.assertTrue(entries[0]['in_3d_present'])
        self.assertFalse(entries[1]['in_3d_present'])

    def test_reads_3d_column_a(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / 'reporttags3D.csv'
        path.write_bytes('Наименование;Класс\nAA-1;X\nBB-2;Y\n'.encode('utf-8'))
        with override_settings(TAG_CHECK_PRIVATE_3D_CSV=str(path)):
            self.assertEqual(tags_from_3d_csv(), {
                'AA-1': {'element_type': 'X', 'location': ''},
                'BB-2': {'element_type': 'Y', 'location': ''},
            })

    def test_sharepoint_library_url(self):
        url = (
            'https://zekarige-my.sharepoint.com/:x:/g/personal/'
            'ta_valeev_asp-aqua_com/IQBNb_kxcaqETIy01UZy-S5RAa2y_r67X3Xh88DGcEbJAcQ'
        )
        self.assertEqual(
            _sharepoint_download_url(url),
            'https://zekarige-my.sharepoint.com/personal/ta_valeev_asp-aqua_com/'
            '_layouts/15/download.aspx?share=IQBNb_kxcaqETIy01UZy-S5RAa2y_r67X3Xh88DGcEbJAcQ',
        )

    def _library_book(self, data_rows):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = '1. Библиотека классов'
        blank = [''] * 15
        ws.append(blank)
        ws.append(blank)
        ws.append(blank)
        for en, ru, element_type, status in data_rows:
            row = [''] * 15
            row[1] = en
            row[2] = ru
            row[11] = element_type
            row[14] = status
            ws.append(row)
        buf = BytesIO()
        wb.save(buf)
        return parse_class_library(buf.getvalue())

    def test_class_library_maps_russian_and_english_names(self):
        library = self._library_book([
            ('VESSELS', 'СОСУДЫ', ':VESSEL-EQUI', ''),
            ('TEMPERATURE TRANSMITTERS', 'ДАТЧИКИ ТЕМПЕРАТУРЫ', ':TT-INST/SUBE/EQUI', ''),
        ])
        self.assertIsNone(compare_class_and_element_type('СОСУДЫ', ':VESSEL-EQUI', library))
        self.assertEqual(
            compare_class_and_element_type('VESSELS', 'PIPE', library),
            ':VESSEL-EQUI',
        )
        self.assertIsNone(compare_class_and_element_type('vessels', 'PIPE', library))
        self.assertIsNone(compare_class_and_element_type('ДАТЧИКИ ТЕМПЕРАТУРЫ', ':TT-INST', library))
        self.assertIsNone(compare_class_and_element_type('ДАТЧИКИ ТЕМПЕРАТУРЫ', 'SUBE', library))
        self.assertIsNone(compare_class_and_element_type('ДАТЧИКИ ТЕМПЕРАТУРЫ', 'EQUI', library))
        self.assertEqual(
            compare_class_and_element_type('ДАТЧИКИ ТЕМПЕРАТУРЫ', ':TT-SUBE', library),
            ':TT-INST/SUBE/EQUI',
        )
        self.assertEqual(
            compare_class_and_element_type('СОСУДЫ', 'PIPE', library),
            ':VESSEL-EQUI',
        )
        self.assertIsNone(compare_class_and_element_type('НЕТ ТАКОГО', 'PIPE', library))
        self.assertIsNone(compare_class_and_element_type('', 'PIPE', library))

    def test_duplicate_class_name_skips_deprecated_status(self):
        library = self._library_book([
            ('DRIER', 'СУШИЛЬНЫЙ АППАРАТ', ':OLD-EQU', 'Упразднён / Deprecated'),
            ('DRYER', 'СУШИЛЬНЫЙ АППАРАТ', ':TH_OTH-EQU', 'Существует / Exists'),
        ])
        self.assertIsNone(
            compare_class_and_element_type('СУШИЛЬНЫЙ АППАРАТ', ':TH_OTH-EQU', library),
        )
        self.assertEqual(
            compare_class_and_element_type('СУШИЛЬНЫЙ АППАРАТ', ':OLD-EQU', library),
            ':TH_OTH-EQU',
        )
        self.assertIsNone(compare_class_and_element_type('DRIER', ':OLD-EQU', library))


class TagCheckPrivateExportTests(TestCase):
    def test_export_filename(self):
        self.assertEqual(
            private_export_filename(date(2026, 10, 12)),
            'commentsASP_2026-10-12.xlsx',
        )

    def test_writes_to_export_dir(self):
        export_dir = tempfile.TemporaryDirectory()
        self.addCleanup(export_dir.cleanup)
        with override_settings(TAG_CHECK_PRIVATE_EXPORT_DIR=export_dir.name):
            display, name = export_private_tag_check(b'excel-bytes', when=date(2026, 10, 12))
        self.assertEqual(name, 'commentsASP_2026-10-12.xlsx')
        self.assertTrue(display.endswith('commentsASP_2026-10-12.xlsx'))
        path = Path(export_dir.name) / name
        self.assertTrue(path.is_file())
        self.assertEqual(path.read_bytes(), b'excel-bytes')


class PrivateAccessTests(SimpleTestCase):
    def test_matches_email_or_username(self):
        user = type('U', (), {
            'is_authenticated': True,
            'username': 'ivan',
            'email': 'ivan@example.com',
        })()
        with override_settings(TAG_CHECK_PRIVATE_USERS=('ivan@example.com',)):
            self.assertTrue(private_tag_check_allowed(user))
        with override_settings(TAG_CHECK_PRIVATE_USERS=('ivan',)):
            self.assertTrue(private_tag_check_allowed(user))
        with override_settings(TAG_CHECK_PRIVATE_USERS=('other',)):
            self.assertFalse(private_tag_check_allowed(user))
        with override_settings(TAG_CHECK_PRIVATE_USERS=()):
            self.assertFalse(private_tag_check_allowed(user))


class PrivateCommentsWorkbookTests(SimpleTestCase):
    def test_sheets_and_filled_columns(self):
        rows = [
            enrich_private_export_row({
                'tag_value': '12450-SS-001',
                'mask_code': 'PIPE',
                'name_ru': 'Идентификация основного оборудования',
                'name_en': 'Identification of main equipment',
                'validation_status': 'hard',
                'errors': '',
                'error_lines': [],
            }, class_name='Трубопровод'),
            enrich_private_export_row({
                'tag_value': '12450-SS-00А',
                'mask_code': 'PIPE',
                'validation_status': 'soft',
                'errors': "Символ 'А' (кириллица) на позиции 12",
                'error_lines': [
                    "Символ 'А' (кириллица) на позиции 12",
                ],
            }),
            enrich_private_export_row({
                'tag_value': '0407.910-SWG-001-1TV-1',
                'mask_code': '',
                'validation_status': '—',
                'errors': 'тег не соответствует ни одной маске',
                'error_lines': [],
            }, class_name='Трансформатор'),
        ]
        wb = openpyxl.load_workbook(BytesIO(_write_private_comments_workbook(rows)))
        self.assertEqual(wb.sheetnames, ['Все теги', 'Ошибки'])
        all_rows = list(wb['Все теги'].iter_rows(values_only=True))
        err_rows = list(wb['Ошибки'].iter_rows(values_only=True))
        self.assertEqual(all_rows[0], _PRIVATE_ALL_HEADERS)
        self.assertEqual(err_rows[0], _PRIVATE_ERR_HEADERS)
        self.assertEqual(all_rows[1][0], '12450-SS-001')
        self.assertEqual(all_rows[1][1], 'Трубопровод')
        self.assertEqual(all_rows[1][2], 'PIPE')
        self.assertIsNone(all_rows[1][3])
        self.assertEqual(all_rows[1][4], 'Идентификация основного оборудования')
        self.assertEqual(all_rows[1][5], 'Identification of main equipment')
        self.assertIsNone(all_rows[1][6])
        self.assertIsNone(all_rows[2][4])
        self.assertIsNone(all_rows[3][4])
        self.assertIsNone(all_rows[3][5])
        self.assertEqual(all_rows[2][0], '12450-SS-00А')
        self.assertEqual(all_rows[2][2], 'PIPE')
        self.assertIn('кириллица', all_rows[2][6] or '')
        self.assertIn('Cyrillic', all_rows[2][7] or '')
        self.assertEqual(all_rows[3][2], 'N/A')
        self.assertEqual(all_rows[3][1], 'Трансформатор')
        self.assertEqual(all_rows[3][6], 'тег не соответствует ни одной маске')
        self.assertEqual(len(err_rows), 3)
        self.assertEqual(err_rows[1][0], '12450-SS-00А')
        self.assertEqual(err_rows[1][6], all_rows[2][6])
        self.assertEqual(err_rows[1][7], all_rows[2][7])
        self.assertIn('Cyrillic', err_rows[1][7] or '')
        self.assertEqual(err_rows[2][0], '0407.910-SWG-001-1TV-1')
        self.assertEqual(err_rows[2][2], 'N/A')
        header = wb['Все теги']['A1']
        self.assertEqual(header.font.color.rgb, '00FFFFFF')
        self.assertTrue(header.font.bold)
        self.assertTrue(str(header.fill.fgColor.rgb).endswith('366092'))
        self.assertGreater(wb['Все теги'].column_dimensions['A'].width, 10)
        self.assertEqual(wb['Все теги'].freeze_panes, 'A2')
        wb.close()

    def test_mask_match_without_3d_presence(self):
        row = enrich_private_export_row({
            'tag_value': '0407.424-IA-1003',
            'mask_code': 'SUB_5.2.1',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }, in_3d_present=False)
        self.assertEqual(row['validation_rule_ID'], 'SUB_5.2.1')
        self.assertEqual(row['errors_rus'], 'Некорректное сопоставление тега AE с 3D')
        self.assertEqual(row['errors_eng'], 'Incorrect mapping of AE tag to 3D')

    def test_tag_missing_from_3d_file(self):
        row = enrich_private_export_row({
            'tag_value': '0407.424-IA-1003',
            'mask_code': 'SUB_5.2.1',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }, found_in_3d=False)
        self.assertEqual(row['errors_rus'], 'Тег отсутствует в 3D')
        self.assertEqual(row['errors_eng'], 'Tag is not present in 3D')

    def test_tag_present_in_3d_file(self):
        row = enrich_private_export_row({
            'tag_value': '0407.424-IA-1003',
            'mask_code': 'SUB_5.2.1',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }, found_in_3d=True)
        self.assertIsNone(row['errors_rus'])

    def test_lookup_uses_ae_tag_against_3d_column(self):
        worker = [{
            'tag_value': 'AA-1',
            'mask_code': 'M',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }, {
            'tag_value': 'BB-2',
            'mask_code': 'M',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }]
        entries = [
            {'tag_value': 'AA-1', 'class_name': '', 'in_3d_present': True},
            {'tag_value': 'BB-2', 'class_name': '', 'in_3d_present': True},
        ]
        rows = enrich_private_export_rows(worker, entries, {
            'AA-1': {'element_type': 'PIPE', 'location': '/KZN'},
        })
        self.assertIsNone(rows[0]['errors_rus'])
        self.assertEqual(rows[0]['location_3d'], '/KZN')
        self.assertEqual(rows[1]['errors_rus'], 'Тег отсутствует в 3D')
        self.assertIsNone(rows[1]['location_3d'])

    def test_class_matches_3d_element_type(self):
        library = {'Насос': (frozenset({':PUMP-EQUI'}), ':PUMP-EQUI')}
        row = enrich_private_export_row({
            'tag_value': 'P-1',
            'mask_code': 'M',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }, class_name='Насос', found_in_3d=True, element_type=':PUMP-EQUI', class_library=library)
        self.assertIsNone(row['errors_rus'])

    def test_class_does_not_match_3d_element_type(self):
        library = {'Насос': (frozenset({':PUMP-EQUI'}), ':PUMP-EQUI')}
        row = enrich_private_export_row({
            'tag_value': 'P-1',
            'mask_code': 'M',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }, class_name='Насос', found_in_3d=True, element_type=':VESSEL-EQUI', class_library=library)
        self.assertEqual(
            row['errors_rus'],
            "В 3D элемент создан типом ':VESSEL-EQUI'. Требуется корректировка на ':PUMP-EQUI'.",
        )
        self.assertEqual(
            row['errors_eng'],
            "В модели элемент создан по типу ':VESSEL-EQUI'. Необходимо изменить на ':PUMP-EQUI'.",
        )

    def test_missing_3d_tag_skips_class_type_check(self):
        library = {'Насос': (frozenset({':PUMP-EQUI'}), ':PUMP-EQUI')}
        row = enrich_private_export_row({
            'tag_value': 'P-1',
            'mask_code': 'M',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }, class_name='Насос', found_in_3d=False, element_type=':VESSEL-EQUI', class_library=library)
        self.assertEqual(row['errors_rus'], 'Тег отсутствует в 3D')

    def test_unknown_class_when_tag_is_in_3d(self):
        row = enrich_private_export_row({
            'tag_value': 'P-1',
            'mask_code': 'M',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }, class_name='Чужой класс', found_in_3d=True, element_type='PIPE', class_library={})
        self.assertIsNone(row['errors_rus'])
        self.assertIsNone(row['errors_eng'])

    def test_lookup_compares_ae_class_with_3d_type(self):
        worker = [{
            'tag_value': 'AA-1',
            'mask_code': 'M',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }, {
            'tag_value': 'BB-2',
            'mask_code': 'M',
            'validation_status': 'hard',
            'errors': '',
            'error_lines': [],
        }]
        entries = [
            {'tag_value': 'AA-1', 'class_name': 'Насос', 'in_3d_present': True},
            {'tag_value': 'BB-2', 'class_name': 'Насос', 'in_3d_present': True},
        ]
        rows = enrich_private_export_rows(
            worker, entries,
            {'AA-1': ':PUMP-EQUI', 'BB-2': 'PIPE'},
            {'Насос': (frozenset({':PUMP-EQUI'}), ':PUMP-EQUI')},
        )
        self.assertIsNone(rows[0]['errors_rus'])
        self.assertEqual(
            rows[1]['errors_rus'],
            "В 3D элемент создан типом 'PIPE'. Требуется корректировка на ':PUMP-EQUI'.",
        )

    def test_unmasked_tag_with_whitespace_errors(self):
        row = enrich_private_export_row({
            'tag_value': '0407.910 SWG',
            'mask_code': '',
            'validation_status': '—',
            'errors': (
                'тег не соответствует ни одной маске\n'
                'Символ (пробел) на позиции 9, в теге не допускается'
            ),
            'error_lines': [
                'тег не соответствует ни одной маске',
                'Символ (пробел) на позиции 9, в теге не допускается',
            ],
        }, class_name='Класс')
        self.assertEqual(row['validation_rule_ID'], 'N/A')
        self.assertIn('пробел', row['errors_rus'] or '')
        self.assertIn('не соответствует ни одной маске', row['errors_rus'] or '')
        self.assertIn('Whitespace', row['errors_eng'] or '')
        self.assertIn('does not match any mask', row['errors_eng'] or '')

    def test_each_remark_is_separate_excel_row(self):
        row = enrich_private_export_row({
            'tag_value': '0407.910 SWG-001',
            'mask_code': '',
            'validation_status': '—',
            'errors': '',
            'error_lines': [
                'тег не соответствует ни одной маске',
                'Символ (пробел) на позиции 9, в теге не допускается',
            ],
        }, class_name='Класс')
        wb = openpyxl.load_workbook(BytesIO(_write_private_comments_workbook([row])))
        all_rows = list(wb['Все теги'].iter_rows(values_only=True))
        err_rows = list(wb['Ошибки'].iter_rows(values_only=True))
        wb.close()
        self.assertEqual(len(all_rows), 3)
        self.assertEqual(len(err_rows), 3)
        self.assertEqual(all_rows[1][0], '0407.910 SWG-001')
        self.assertEqual(all_rows[2][0], '0407.910 SWG-001')
        self.assertEqual(all_rows[1][6], 'тег не соответствует ни одной маске')
        self.assertIn('пробел', all_rows[2][6] or '')
        self.assertNotIn('\n', all_rows[1][6] or '')
        self.assertNotIn('\n', all_rows[2][6] or '')

    def test_translate_cyrillic_error(self):
        ru = "Символ 'А' (кириллица) на позиции 12"
        en = translate_error_to_english(ru)
        self.assertIn('Cyrillic', en)
        self.assertIn('position 12', en)
