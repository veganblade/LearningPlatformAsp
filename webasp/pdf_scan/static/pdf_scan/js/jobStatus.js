document.addEventListener('DOMContentLoaded', function () {
    // Обновление статуса задания
    var live = document.getElementById('job-live');
    if (!live) return;

    var statusUrl = live.dataset.statusUrl;
    var excelUrl = live.dataset.excelUrl;
    var pdfUrl = live.dataset.pdfUrl;
    var zipUrl = live.dataset.zipUrl;
    var done = live.dataset.finished === 'true';
    var badge = document.getElementById('job-status-badge');
    var pctEl = document.getElementById('job-progress');
    var capEl = document.getElementById('job-progress-caption');
    var fill = document.getElementById('progress-fill');
    var barWrap = document.getElementById('progress-wrap');
    var logBox = document.getElementById('job-log');
    var hint = document.getElementById('job-hint');
    var dl = document.getElementById('download-actions');
    var upd = document.getElementById('job-updated');

    function addDl(id, href, text) {
        if (document.getElementById(id) || !dl) return;
        var a = document.createElement('a');
        a.id = id;
        a.href = href;
        a.className = 'action-btn action-btn--primary';
        a.textContent = text;
        dl.appendChild(a);
    }

    function tick() {
        if (done) return;
        fetch(statusUrl, {headers: {'X-Requested-With': 'XMLHttpRequest'}})
            .then(function (r) { return r.json(); })
            .then(function (d) {
                badge.textContent = d.status_display;
                badge.className = 'badge badge-' + d.status;
                pctEl.textContent = d.progress;
                if (capEl && d.progress_caption) capEl.textContent = d.progress_caption;
                fill.style.width = d.progress + '%';
                logBox.textContent = d.result_text || 'пока пусто';
                if (upd && d.updated_at) upd.textContent = d.updated_at;
                if (d.status === 'running') {
                    barWrap.hidden = false;
                    if (hint) hint.hidden = true;
                }
                if (d.excel_ready) addDl('download-excel', excelUrl, 'Скачать Excel');
                if (d.pdf_ready) addDl('download-pdf', pdfUrl, 'Скачать PDF');
                if (d.zip_ready) addDl('download-zip', zipUrl, 'Скачать ZIP');
                var retry = document.getElementById('job-retry');
                var head = document.getElementById('job-head-actions');
                if (d.can_retry) {
                    if (!retry && head) {
                        var csrf = document.querySelector('meta[name="csrf-token"]');
                        var form = document.createElement('form');
                        form.method = 'post';
                        form.action = '';
                        form.className = 'inline-form';
                        form.id = 'job-retry';
                        form.innerHTML =
                            '<input type="hidden" name="csrfmiddlewaretoken" value="' +
                            (csrf ? csrf.getAttribute('content') : '') +
                            '"><input type="hidden" name="action" value="requeue">' +
                            '<button type="submit" class="action-btn action-btn--secondary">↺ Повторить</button>';
                        var del = head.querySelector('input[name="action"][value="delete"]');
                        if (del && del.form) head.insertBefore(form, del.form);
                        else head.appendChild(form);
                    }
                } else if (retry) {
                    retry.remove();
                }
                if (d.finished) {
                    done = true;
                    barWrap.hidden = true;
                    if (hint) hint.hidden = true;
                    return;
                }
                setTimeout(tick, 2500);
            })
            .catch(function () { setTimeout(tick, 4000); });
    }

    if (!done) tick();
    window.addEventListener('pageshow', function (e) {
        if (e.persisted && !done) tick();
    });
});
