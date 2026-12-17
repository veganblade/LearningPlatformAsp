import csv
import os
import re
import shutil
import tempfile
import threading
import zipfile
from datetime import timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.db import close_old_connections
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import (
    ClashJob, ClashTest, ClashResult, ClashFilterRule,
)
from .forms import ClashUploadForm, ClashFilterRuleForm
from .parser import parse_file

from .permissions import (
    teacher_or_admin_required,
    can_view_clash_job,
    can_edit_clash_job,
    can_change_status,
)


# ============================================================
# СПИСОК ЗАДАНИЙ + ЗАГРУЗКА
# ============================================================

@login_required
@teacher_or_admin_required
def clash_list(request):
    jobs = ClashJob.objects.filter(user=request.user).order_by('-created_at')
    form = ClashUploadForm()

    if request.method == 'POST':
        form = ClashUploadForm(request.POST, request.FILES)
        if form.is_valid():
            job = form.save(commit=False)
            job.user = request.user
            job.original_filename = request.FILES['file'].name
            job.status = 'queued'
            job.progress = 0
            job.save()

            # Запускаем парсинг в фоне
            def _run(job_id):
                try:
                    j = ClashJob.objects.get(pk=job_id)
                    _parse_job(j)
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    print(f'[ClashScan] Ошибка в потоке парсинга job={job_id}: {e}')
                finally:
                    close_old_connections()

            threading.Thread(target=_run, args=(job.pk,), daemon=True).start()

            messages.success(request, f'Файл «{job.original_filename}» принят в обработку.')
            return redirect('clash_scan:clash_detail', pk=job.pk)

    return render(request, 'clash_scan/clash_list.html', {'jobs': jobs, 'form': form})


# ============================================================
# ДЕТАЛИ ЗАДАНИЯ (таблица коллизий с применением правил)
# ============================================================

@login_required
def clash_detail(request, pk):
    job = get_object_or_404(ClashJob, pk=pk)
    if not can_view_clash_job(request.user, job):
        messages.error(request, 'У вас нет доступа к этому отчёту.')
        return redirect('clash_scan:student_dashboard')

    # Если это студент — редиректим на рабочий экран
    if request.user.role == 'student':
        return redirect('clash_scan:clash_work', pk=job.pk)
    
    tests = job.tests.prefetch_related('clashes').all()
    rules = ClashFilterRule.objects.filter(user=request.user, is_active=True)

    show_hidden = request.GET.get('show_hidden') == '1'

    filtered = []
    total_hidden = 0
    total_shown = 0

    for test in tests:
        if _test_hidden_by_rules(test, rules):
            continue

        clashes = []
        for c in test.clashes.all():
            hide, reason, priority = _apply_rules_to_clash(c, rules)

            if hide:
                total_hidden += 1
                if show_hidden:
                    c.hide_reason_view = reason
                    c.priority_view = priority
                    clashes.append(c)
                continue

            c.priority_view = priority
            c.hide_reason_view = ''
            clashes.append(c)
            total_shown += 1    

        if clashes:
            filtered.append({'test': test, 'clashes': clashes})

    context = {
        'job': job,
        'filtered': filtered,
        'rules': rules,
        'show_hidden': show_hidden,
        'total_hidden': total_hidden,
        'total_shown': total_shown,
    }
    return render(request, 'clash_scan/clash_detail.html', context)


# ============================================================
# API СТАТУСА ЗАДАНИЯ (для прогресс-бара)
# ============================================================

@login_required
def api_job_status(request, pk):
    job = get_object_or_404(ClashJob, pk=pk)
    if not can_view_clash_job(request.user, job):
        return JsonResponse({'error': 'forbidden'}, status=403)
    return JsonResponse({
        'status': job.status,
        'status_display': job.get_status_display(),
        'progress': job.progress,
        'total_tests': job.total_tests,
        'total_clashes': job.total_clashes,
        'error_message': job.error_message,
        'is_finished': job.status in ('done', 'failed'),
    })


# ============================================================
# УДАЛЕНИЕ / ПЕРЕОБРАБОТКА / ЭКСПОРТ
# ============================================================

@login_required
@teacher_or_admin_required
def clash_delete(request, pk):
    job = get_object_or_404(ClashJob, pk=pk, user=request.user)

    # Удаляем папку media/clash_scan/<job_id>/
    job_dir = os.path.join(settings.MEDIA_ROOT, 'clash_scan', str(job.pk))
    if os.path.isdir(job_dir):
        try:
            shutil.rmtree(job_dir)
        except OSError as e:
            print(f'Не удалось удалить папку {job_dir}: {e}')

    # Удаляем сам загруженный файл
    if job.file and os.path.isfile(job.file.path):
        try:
            os.remove(job.file.path)
        except OSError as e:
            print(f'Не удалось удалить файл {job.file.path}: {e}')

    job.delete()
    messages.success(request, 'Задание удалено.')
    return redirect('clash_scan:clash_list')


@login_required
@teacher_or_admin_required
def clash_reparse(request, pk):
    job = get_object_or_404(ClashJob, pk=pk, user=request.user)
    job.status = 'queued'
    job.progress = 0
    job.error_message = ''
    job.save(update_fields=['status', 'progress', 'error_message'])

    def _run(job_id):
        try:
            j = ClashJob.objects.get(pk=job_id)
            _parse_job(j)
        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f'[ClashScan] Ошибка в потоке переобработки job={job_id}: {e}')
        finally:
            close_old_connections()

    threading.Thread(target=_run, args=(job.pk,), daemon=True).start()

    messages.success(request, 'Файл поставлен на переобработку.')
    return redirect('clash_scan:clash_detail', pk=job.pk)


@login_required
def clash_export(request, pk):
    job = get_object_or_404(ClashJob, pk=pk, user=request.user)
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = f'attachment; filename="clash_{job.pk}.csv"'
    response.write('\ufeff')

    writer = csv.writer(response, delimiter=';')
    writer.writerow([
        'Тест', 'Элемент 1', 'Элемент 2', 'Статус', 'Расстояние',
        'Сетка', 'Точка', 'GUID 1', 'GUID 2', 'Превью',
    ])
    for test in job.tests.all():
        for c in test.clashes.all():
            writer.writerow([
                test.name, c.item1, c.item2, c.status, c.distance,
                c.grid_location, c.clash_point, c.guid1, c.guid2, c.image,
            ])
    return response


# ============================================================
# ПРАВИЛА ФИЛЬТРАЦИИ (CRUD)
# ============================================================

@login_required
@teacher_or_admin_required
def rules_list(request):
    rules = ClashFilterRule.objects.filter(user=request.user)
    return render(request, 'clash_scan/rules_list.html', {'rules': rules})


@login_required
@teacher_or_admin_required
def rule_add(request):
    if request.method == 'POST':
        form = ClashFilterRuleForm(request.POST)
        if form.is_valid():
            rule = form.save(commit=False)
            rule.user = request.user
            rule.save()
            messages.success(request, 'Правило добавлено.')
            return redirect('clash_scan:rules_list')
    else:
        form = ClashFilterRuleForm()
    return render(request, 'clash_scan/rule_form.html', {'form': form})


@login_required
@teacher_or_admin_required
def rule_delete(request, pk):
    rule = get_object_or_404(ClashFilterRule, pk=pk, user=request.user)
    rule.delete()
    messages.success(request, 'Правило удалено.')
    return redirect('clash_scan:rules_list')


@login_required
@teacher_or_admin_required
def rule_toggle(request, pk):
    rule = get_object_or_404(ClashFilterRule, pk=pk, user=request.user)
    rule.is_active = not rule.is_active
    rule.save(update_fields=['is_active'])
    return JsonResponse({'success': True, 'is_active': rule.is_active})


# ============================================================
# ЛОГИКА ПРИМЕНЕНИЯ ПРАВИЛ
# ============================================================

def _test_hidden_by_rules(test, rules):
    """
    Скрыть весь тест, если его название попало под правило
    с condition='always', action='hide' и пустыми disc-полями.
    """
    for rule in rules:
        if rule.condition != 'always' or rule.action != 'hide':
            continue
        if rule.disc1_contains or rule.disc2_contains:
            continue
        if rule.name.lower() in test.name.lower():
            return True
    return False


def _matches_rule(clash, rule):
    """Проверяет, подходит ли коллизия под правило."""
    if rule.disc1_contains:
        needle = rule.disc1_contains.lower()
        hay1 = ((clash.item1 or '') + ' ' + (clash.item1_path or '')).lower()
        if needle not in hay1:
            return False

    if rule.disc2_contains:
        needle = rule.disc2_contains.lower()
        hay2 = ((clash.item2 or '') + ' ' + (clash.item2_path or '')).lower()
        if needle not in hay2:
            return False

    if rule.condition == 'always':
        return True

    d_str = (clash.distance or '').replace(',', '.')
    m = re.search(r'-?\d+\.?\d*', d_str)
    if not m:
        return False
    try:
        distance = abs(float(m.group()))
    except ValueError:
        return False

    tol = rule.tolerance_mm or 0
    if rule.condition == 'distance_lte':
        return distance <= tol
    if rule.condition == 'distance_gt':
        return distance > tol
    return False

def _apply_rules_to_clash(clash, rules):
    """
    Возвращает (hide, reason, priority).
    Правила применяются в порядке приоритета (1 — раньше).
    action='show' перебивает ранее установленный hide.
    """
    hide = False
    reason = ''
    priority = 2

    sorted_rules = sorted(rules, key=lambda r: r.priority)

    for rule in sorted_rules:
        if not _matches_rule(clash, rule):
            continue

        if rule.action == 'hide':
            hide = True
            reason = f'Правило «{rule.name}»'
        elif rule.action == 'show':
            hide = False
            reason = ''
            priority = rule.priority

    return hide, reason, priority


# ============================================================
# ПАРСИНГ ЗАДАНИЯ (в фоне)
# ============================================================

def _parse_job(job):
    job.status = 'parsing'
    job.progress = 5
    job.save(update_fields=['status', 'progress'])

    try:
        original_path = job.file.path
        ext = os.path.splitext(original_path)[1].lower()

        job_dir = os.path.join(settings.MEDIA_ROOT, 'clash_scan', str(job.pk))
        images_dir = os.path.join(job_dir, 'images')
        os.makedirs(images_dir, exist_ok=True)

        html_path = None

        if ext == '.zip':
            job.file_type = 'zip'
            job.progress = 10
            job.save(update_fields=['file_type', 'progress'])

            with tempfile.TemporaryDirectory() as tmpdir:
                with zipfile.ZipFile(original_path, 'r') as zf:
                    zf.extractall(tmpdir)

                job.progress = 20
                job.save(update_fields=['progress'])

                # Ищем HTML
                html_src = None
                for root, dirs, files in os.walk(tmpdir):
                    for fname in files:
                        low = fname.lower()
                        if low.endswith('.html') or low.endswith('.htm'):
                            html_src = os.path.join(root, fname)
                            break
                    if html_src:
                        break

                if not html_src:
                    job.status = 'failed'
                    job.error_message = 'В архиве не найден HTML-файл.'
                    job.progress = 100
                    job.save()
                    return

                html_path = os.path.join(job_dir, 'report.html')
                shutil.copy2(html_src, html_path)

                # Копируем картинки
                image_files = []
                for root, dirs, files in os.walk(tmpdir):
                    for fname in files:
                        if fname.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.bmp')):
                            image_files.append(os.path.join(root, fname))

                total_images = len(image_files) or 1
                for idx, src in enumerate(image_files):
                    try:
                        shutil.copy2(src, os.path.join(images_dir, os.path.basename(src)))
                    except OSError as e:
                        print(f'Не удалось скопировать {src}: {e}')
                    p = 20 + int(20 * (idx + 1) / total_images)
                    ClashJob.objects.filter(pk=job.pk).update(progress=p)

        elif ext == '.xml':
            job.file_type = 'xml'
            html_path = original_path
            job.progress = 40
            job.save(update_fields=['file_type', 'progress'])
        else:
            job.file_type = 'html'
            html_path = original_path
            job.progress = 40
            job.save(update_fields=['file_type', 'progress'])

        # Парсинг файла
        ClashJob.objects.filter(pk=job.pk).update(progress=50)
        tests_data = parse_file(html_path)
        if not tests_data:
            job.status = 'failed'
            job.error_message = 'Не удалось распознать коллизии в файле.'
            job.progress = 100
            job.save()
            return

        ClashJob.objects.filter(pk=job.pk).update(progress=60)

        # Очищаем старые тесты
        job.tests.all().delete()

        total_clashes = sum(len(t['rows']) for t in tests_data) or 1
        created = 0
        total = 0

        for i, t in enumerate(tests_data):
            test = ClashTest.objects.create(
                job=job, name=t['name'][:500], order=i, total=len(t['rows'])
            )
            for j, r in enumerate(t['rows']):
                ClashResult.objects.create(
                        test=test,
                        item1=r.get('item1', '')[:2000],
                        item2=r.get('item2', '')[:2000],
                        item1_path=r.get('item1_path', '')[:5000],
                        item2_path=r.get('item2_path', '')[:5000],
                        status=r.get('status', '')[:50],
                        distance=r.get('distance', '')[:50],
                        grid_location=r.get('grid_location', '')[:100],
                        clash_point=r.get('clash_point', '')[:200],
                        guid1=r.get('item1_guid', '')[:100],
                        guid2=r.get('item2_guid', '')[:100],
                        switchback_url=r.get('switchback_url', '')[:500],
                        image=r.get('image', '')[:255],
                        grs_bore1=r.get('item1_grs_bore', '')[:200],
                        grs_desc1=r.get('item1_grs_desc', '')[:500],
                        grs_sequ1=r.get('item1_grs_sequ', '')[:200],
                        grs_bore2=r.get('item2_grs_bore', '')[:200],
                        grs_desc2=r.get('item2_grs_desc', '')[:500],
                        grs_sequ2=r.get('item2_grs_sequ', '')[:200],
                        order=j,
                )
                created += 1
                if created % 50 == 0 or created == total_clashes:
                    p = 60 + int(39 * created / total_clashes)
                    ClashJob.objects.filter(pk=job.pk).update(progress=p)

            total += len(t['rows'])

        job.status = 'done'
        job.progress = 100
        job.total_clashes = total
        job.total_tests = len(tests_data)
        job.parsed_at = timezone.now()
        job.save()

    except Exception as e:
        import traceback
        traceback.print_exc()
        ClashJob.objects.filter(pk=job.pk).update(
            status='failed',
            error_message=str(e),
            progress=100,
        )


@login_required
def student_dashboard(request):
    return render(request, 'clash_scan/student_dashboard.html', {})


@login_required
def clash_work(request, pk):
    return render(request, 'clash_scan/clash_work.html', {})