document.addEventListener('DOMContentLoaded', function () {
    var zone = document.getElementById('pdf-drop');
    var input = document.getElementById('pdf_files');
    var label = document.getElementById('pdf-files-label');
    var paths = document.getElementById('id_pdf_paths');
    var uploadPanel = document.getElementById('source-upload');
    var sharePanel = document.getElementById('source-share');
    var modeRadios = document.querySelectorAll('#source-mode input[name="source_mode"]');
    var uploadForm = document.getElementById('pdf-upload-form');
    if (!zone || !input || !label || !uploadPanel || !sharePanel) return;

    var fields = [
        {name: 'profile', key: 'pdfScanProfile', dataKey: 'scanProfile'},
        {name: 'processing_mode', key: 'pdfScanMode', dataKey: 'scanMode'},
        {name: 'output_mode', key: 'pdfScanOutput', dataKey: 'scanOutput'},
    ];
    var sourceKey = 'pdfScanSource';

    function applySourceMode(mode, persist) {
        if (mode !== 'share') mode = 'upload';
        uploadPanel.hidden = mode !== 'upload';
        sharePanel.hidden = mode !== 'share';
        for (var i = 0; i < modeRadios.length; i++) {
            modeRadios[i].checked = modeRadios[i].value === mode;
        }
        if (persist) localStorage.setItem(sourceKey, mode);
    }

    function pickRadio(name, value) {
        if (!value) return;
        var el = document.querySelector('input[name="' + name + '"][value="' + value + '"]');
        if (el) el.checked = true;
    }

    function csrfToken() {
        var meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    function syncPrefsToServer() {
        if (!uploadForm || !uploadForm.dataset.prefsUrl) return;
        var body = new FormData();
        for (var i = 0; i < fields.length; i++) {
            var picked = document.querySelector('input[name="' + fields[i].name + '"]:checked');
            if (picked) body.append(fields[i].name, picked.value);
        }
        var src = document.querySelector('#source-mode input[name="source_mode"]:checked');
        if (src) body.append('source_mode', src.value);
        fetch(uploadForm.dataset.prefsUrl, {
            method: 'POST',
            headers: {
                'X-CSRFToken': csrfToken(),
                'X-Requested-With': 'XMLHttpRequest',
            },
            body: body,
        });
    }

    function savePrefs() {
        for (var i = 0; i < fields.length; i++) {
            var picked = document.querySelector('input[name="' + fields[i].name + '"]:checked');
            if (picked) localStorage.setItem(fields[i].key, picked.value);
        }
        var src = document.querySelector('#source-mode input[name="source_mode"]:checked');
        if (src) localStorage.setItem(sourceKey, src.value);
        syncPrefsToServer();
    }

    function applyServerPrefs() {
        if (!uploadForm || !uploadForm.dataset || !uploadForm.dataset.scanProfile) return false;
        for (var i = 0; i < fields.length; i++) {
            var stored = localStorage.getItem(fields[i].key);
            var value = stored || uploadForm.dataset[fields[i].dataKey];
            pickRadio(fields[i].name, value);
            if (value) localStorage.setItem(fields[i].key, value);
        }
        var source = localStorage.getItem(sourceKey) || uploadForm.dataset.scanSource || 'upload';
        if (paths && paths.value.replace(/\s/g, '')) source = 'share';
        applySourceMode(source, true);
        return true;
    }

    if (!applyServerPrefs()) {
        for (var i = 0; i < fields.length; i++) {
            pickRadio(fields[i].name, localStorage.getItem(fields[i].key));
        }
        var startMode = localStorage.getItem(sourceKey) || 'upload';
        if (paths && paths.value.replace(/\s/g, '')) startMode = 'share';
        applySourceMode(startMode, true);
    }
    syncPrefsToServer();

    for (var f = 0; f < fields.length; f++) {
        var radios = document.querySelectorAll('input[name="' + fields[f].name + '"]');
        for (var r = 0; r < radios.length; r++) {
            radios[r].addEventListener('change', savePrefs);
        }
    }
    for (var m = 0; m < modeRadios.length; m++) {
        modeRadios[m].addEventListener('change', function () {
            applySourceMode(this.value, true);
            savePrefs();
        });
    }

    function names() {
        if (!input.files || !input.files.length) {
            label.textContent = 'Файлы не выбраны. Можно перетащить сюда.';
            return;
        }
        var list = [];
        for (var i = 0; i < input.files.length; i++) {
            list.push(input.files[i].name);
        }
        label.textContent = list.join(', ');
    }

    input.addEventListener('change', names);

    zone.addEventListener('dragover', function (e) {
        e.preventDefault();
        zone.classList.add('is-drag');
    });
    zone.addEventListener('dragleave', function () {
        zone.classList.remove('is-drag');
    });
    zone.addEventListener('drop', function (e) {
        e.preventDefault();
        zone.classList.remove('is-drag');
        if (!e.dataTransfer || !e.dataTransfer.files.length) return;
        input.files = e.dataTransfer.files;
        names();
    });
});
