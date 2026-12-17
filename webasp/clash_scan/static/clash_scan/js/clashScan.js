// ============================================================
// clashScan.js — логика страницы ClashScan
// ============================================================

document.addEventListener('DOMContentLoaded', function () {

    // ============================================================
    // 1. Драг-н-дроп для загрузки файла (на странице списка)
    // ============================================================
    var drop = document.getElementById('clash-drop');
    var input = drop ? drop.querySelector('input[type="file"]') : null;
    var label = document.getElementById('clash-files-label');

    if (drop && input && label) {
        input.addEventListener('change', function () {
            label.textContent = input.files.length
                ? Array.from(input.files).map(function (f) { return f.name; }).join(', ')
                : 'Файл не выбран. Можно перетащить сюда.';
        });

        drop.addEventListener('dragover', function (e) {
            e.preventDefault();
            drop.classList.add('is-drag');
        });
        drop.addEventListener('dragleave', function () {
            drop.classList.remove('is-drag');
        });
        drop.addEventListener('drop', function (e) {
            e.preventDefault();
            drop.classList.remove('is-drag');
            if (e.dataTransfer && e.dataTransfer.files.length) {
                input.files = e.dataTransfer.files;
                input.dispatchEvent(new Event('change'));
            }
        });
    }

    // ============================================================
    // 2. Копирование GUID в буфер обмена (на странице отчёта)
    // ============================================================
    document.querySelectorAll('.copy-guid').forEach(function (btn) {
        btn.addEventListener('click', function () {
            var g1 = (btn.dataset.guid1 || '').trim();
            var g2 = (btn.dataset.guid2 || '').trim();
            var text = [g1, g2].filter(Boolean).join('\n');

            if (!text) return;

            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(text).then(function () {
                    showCopyFeedback(btn);
                }).catch(function () {
                    fallbackCopy(text, btn);
                });
            } else {
                fallbackCopy(text, btn);
            }
        });
    });

    function showCopyFeedback(btn) {
        var old = btn.textContent;
        btn.textContent = '✓ Скопировано';
        btn.classList.add('copied');
        setTimeout(function () {
            btn.textContent = old;
            btn.classList.remove('copied');
        }, 1500);
    }

    function fallbackCopy(text, btn) {
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.left = '-9999px';
        document.body.appendChild(ta);
        ta.select();
        try {
            document.execCommand('copy');
            showCopyFeedback(btn);
        } catch (e) {
            alert('Не удалось скопировать. GUID:\n' + text);
        }
        document.body.removeChild(ta);
    }
});

// ============================================================
// 3. Модальное окно для увеличенного превью
// ============================================================
document.addEventListener('DOMContentLoaded', function () {
    var modal = document.getElementById('clashImageModal');
    var modalImg = document.getElementById('clashImageModalImg');
    var backdrop = modal ? modal.querySelector('.clash-image-modal-backdrop') : null;
    var closeBtn = modal ? modal.querySelector('.clash-image-modal-close') : null;

    if (!modal || !modalImg) return;

    document.querySelectorAll('.clash-thumb').forEach(function (thumb) {
        thumb.addEventListener('click', function () {
            var full = thumb.dataset.full || thumb.src;
            modalImg.src = full;
            modal.style.display = 'flex';
            document.body.classList.add('no-scroll');
        });
    });

    function closeModal() {
        modal.style.display = 'none';
        modalImg.src = '';
        document.body.classList.remove('no-scroll');
    }

    if (backdrop) backdrop.addEventListener('click', closeModal);
    if (closeBtn) closeBtn.addEventListener('click', closeModal);

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && modal.style.display === 'flex') {
            closeModal();
        }
    });
});

// ============================================================
// 4. Опрос статуса обработки отчёта
// ============================================================
document.addEventListener('DOMContentLoaded', function () {
    var panel = document.getElementById('clashProgressPanel');
    if (!panel) return;

    // Если уже done/failed — ничего не делаем
    if (panel.dataset.isFinished === 'true') {
        panel.style.display = 'none';
        return;
    }

    var fill = document.getElementById('clashProgressFill');
    var percentEl = document.getElementById('clashProgressPercent');
    var statusEl = document.getElementById('clashProgressStatus');
    var url = panel.dataset.statusUrl;

    function poll() {
        fetch(url, {
            headers: {'X-Requested-With': 'XMLHttpRequest'},
            credentials: 'same-origin',
        })
        .then(function (r) { return r.json(); })
        .then(function (data) {
            if (fill) fill.style.width = data.progress + '%';
            if (percentEl) percentEl.textContent = data.progress + '%';
            if (statusEl) statusEl.textContent = data.status_display;

            if (data.is_finished) {
                // Скрываем панель и перезагружаем страницу,
                // чтобы подтянуть финальные данные (таблицу, счётчики)
                panel.style.display = 'none';
                if (data.status === 'failed') {
                    alert('Ошибка обработки: ' + (data.error_message || 'неизвестная'));
                }
                setTimeout(function () {
                    window.location.reload();
                }, 800);
                return;
            }
            setTimeout(poll, 1500);
        })
        .catch(function () {
            setTimeout(poll, 3000);
        });
    }

    poll();
});