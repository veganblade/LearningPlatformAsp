document.addEventListener('DOMContentLoaded', function () {
    var box = document.getElementById('job-table');
    if (!box || !box.dataset.url) return;

    var timer;

    function tick() {
        fetch(box.dataset.url, {headers: {'X-Requested-With': 'XMLHttpRequest'}})
            .then(function (r) { return r.json(); })
            .then(function (data) {
                var waiting = false;
                var list = data.jobs || [];
                for (var i = 0; i < list.length; i++) {
                    var j = list[i];
                    var badge = document.getElementById('st-' + j.id);
                    if (badge) {
                        badge.textContent = j.status === 'running' ? (j.progress + '%') : j.status_display;
                        badge.className = 'status-chip badge-' + j.status;
                        if (j.status === 'running') badge.style.setProperty('--pct', j.progress);
                        else badge.style.removeProperty('--pct');
                    }
                    var xlsx = document.getElementById('dl-xlsx-' + j.id);
                    var pdf = document.getElementById('dl-pdf-' + j.id);
                    if (xlsx) xlsx.hidden = !j.excel_ready;
                    if (pdf) pdf.hidden = !j.pdf_ready;
                    var zip = document.getElementById('dl-zip-' + j.id);
                    if (zip) zip.hidden = !j.zip_ready;
                    var retry = document.getElementById('rq-' + j.id);
                    if (retry) retry.hidden = !j.can_retry;
                    if (!j.finished) waiting = true;
                }
                timer = setTimeout(tick, waiting ? 2000 : 8000);
            })
            .catch(function () {
                timer = setTimeout(tick, 5000);
            });
    }

    tick();
    window.addEventListener('pageshow', function (e) {
        if (!e.persisted) return;
        if (timer) clearTimeout(timer);
        tick();
    });

    var pickAll = document.getElementById('select-all-jobs');
    var rowBoxes = box.querySelectorAll('input[name="pk"]');

    function syncHead() {
        if (!pickAll) return;
        var n = 0;
        for (var i = 0; i < rowBoxes.length; i++) {
            if (rowBoxes[i].checked) n++;
        }
        pickAll.checked = rowBoxes.length > 0 && n === rowBoxes.length;
        pickAll.indeterminate = n > 0 && n < rowBoxes.length;
    }

    if (pickAll) {
        pickAll.addEventListener('change', function () {
            for (var i = 0; i < rowBoxes.length; i++) {
                rowBoxes[i].checked = pickAll.checked;
            }
            pickAll.indeterminate = false;
        });
    }
    for (var r = 0; r < rowBoxes.length; r++) {
        rowBoxes[r].addEventListener('change', syncHead);
    }
});
