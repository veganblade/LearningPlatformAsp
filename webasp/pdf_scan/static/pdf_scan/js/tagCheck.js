document.addEventListener('DOMContentLoaded', function () {
    var profileKey = 'pdfScanProfile';
    var modeKey = 'tagCheckMode';
    var form = document.getElementById('tag-check-form');
    var profileInput = document.getElementById('tag-check-profile');
    var panelOne = document.getElementById('tag-panel-one');
    var panelFile = document.getElementById('tag-panel-file');
    var modeRoot = document.getElementById('tag-check-mode');

    var profileLabel = document.getElementById('tag-check-profile-label');

    function profileLabels() {
        if (!form || !form.dataset.profileLabels) return {};
        try {
            return JSON.parse(form.dataset.profileLabels);
        } catch (e) {
            return {};
        }
    }

    function csrfToken() {
        var meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    function applyProfile(value, sync) {
        if (!value) return;
        var labels = profileLabels();
        if (profileInput) profileInput.value = value;
        if (profileLabel) {
            profileLabel.textContent = labels[value] || value;
        }
        if (sync && form && form.dataset.prefsUrl) {
            var body = new FormData();
            body.append('profile', value);
            fetch(form.dataset.prefsUrl, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrfToken(),
                    'X-Requested-With': 'XMLHttpRequest',
                },
                body: body,
            });
        }
    }

    if (form && profileInput) {
        var tokenInput = form.querySelector('input[name="token"]');
        var savedResult = tokenInput && tokenInput.value;
        if (savedResult) {
            applyProfile(form.dataset.scanProfile || profileInput.value, false);
        } else {
            var value = localStorage.getItem(profileKey) || form.dataset.scanProfile || profileInput.value;
            applyProfile(value, true);
        }
    }

    function applyTagMode(mode, persist) {
        if (mode !== 'file') {
            mode = 'one';
        }
        if (panelOne) {
            panelOne.hidden = mode !== 'one';
        }
        if (panelFile) {
            panelFile.hidden = mode !== 'file';
        }
        if (modeRoot) {
            var radios = modeRoot.querySelectorAll('input[name="tag_check_mode"]');
            for (var i = 0; i < radios.length; i++) {
                radios[i].checked = radios[i].value === mode;
            }
        }
        if (persist) {
            localStorage.setItem(modeKey, mode);
        }
    }

    if (form && modeRoot) {
        var start = form.dataset.resultMode || localStorage.getItem(modeKey) || 'one';
        applyTagMode(start, false);
        var modeRadios = modeRoot.querySelectorAll('input[name="tag_check_mode"]');
        for (var m = 0; m < modeRadios.length; m++) {
            modeRadios[m].addEventListener('change', function () {
                applyTagMode(this.value, true);
            });
        }
    }

    var zone = document.getElementById('tag-drop');
    var input = document.getElementById('tag_file');
    var label = document.getElementById('tag-file-label');
    if (!zone || !input || !label) {
        return;
    }

    function names() {
        if (!input.files || !input.files.length) {
            label.textContent = 'Файл не выбран. Можно перетащить сюда.';
            return;
        }
        label.textContent = input.files[0].name;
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
