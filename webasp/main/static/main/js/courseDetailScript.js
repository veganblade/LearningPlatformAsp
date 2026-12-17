function getCsrfToken() {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, 10) === ('csrftoken=')) {
                cookieValue = decodeURIComponent(cookie.substring(10));
                break;
            }
        }
    }
    if (!cookieValue) {
        const metaTag = document.querySelector('meta[name="csrf-token"]');
        if (metaTag) cookieValue = metaTag.getAttribute('content');
    }
    return cookieValue;
}

function renderTags() {
    const tagsContainer = document.getElementById('tagsContainer');
    if (!tagsContainer) return;
    const tagsString = tagsContainer.getAttribute('data-tags') || '';
    if (!tagsString || tagsString === 'None') {
        tagsContainer.innerHTML = '<span class="no-tags">Нет тегов</span>';
        return;
    }
    const tags = tagsString.split(',');
    tagsContainer.innerHTML = tags.map(tag => `<span class="tag">${tag.trim()}</span>`).join('');
}

let unsavedLesson = null;
let currentMaterialLessonId = null;
let currentMaterialType = null;
let isUploading = false;

// ========== ОБРАБОТКА ВЫБОРА ТИПА МАТЕРИАЛА ==========
document.addEventListener('click', async (e) => {
    const item = e.target.closest('.materials-dropdown-item');
    if (!item) return;
    const wrapper = item.closest('.materials-btn-wrapper');
    if (!wrapper) return;
    const lessonId = wrapper.getAttribute('data-lesson-id');
    if (!lessonId) {
        alert('Сначала сохраните урок');
        return;
    }
    const type = item.getAttribute('data-type');

    if (type === 'quiz') {
        const formData = new FormData();
        formData.append('lesson_id', lessonId);
        formData.append('title', 'Тест');
        formData.append('resource_type', 'quiz');

        try {
            const res = await fetch('/api/resource/create/', {
                method: 'POST',
                headers: { 'X-CSRFToken': getCsrfToken() },
                body: formData
            });
            if (!res.ok) {
                throw new Error(`Ошибка сервера: ${res.status}`);
            }
            const data = await res.json();
            if (data.success) {
                openQuizModal(data.resource_id);
                updateLessonResourcesList(lessonId);
            } else {
                alert('Ошибка создания теста: ' + (data.error || 'Неизвестная ошибка'));
            }
        } catch (err) {
            console.error('Ошибка при создании теста:', err);
            alert('Не удалось создать тест. Проверьте консоль (F12).');
        }
        return;
    }

    currentMaterialType = type;
    currentMaterialLessonId = lessonId;
    openMaterialModal(lessonId, type);
});

// ========== МОДАЛЬНОЕ ОКНО ТЕСТА ==========
let currentQuizResourceId = null;

function openQuizModal(resourceId) {
    currentQuizResourceId = resourceId;
    const modal = document.getElementById('quizManageModal');
    const content = document.getElementById('quizManageContent');
    if (!modal || !content) {
        alert('Модальное окно теста не найдено на странице');
        return;
    }
    content.innerHTML = '<div style="text-align:center;padding:40px;">Загрузка...</div>';
    modal.classList.add('show');
    document.body.classList.add('no-scroll');

    fetch(`/api/resource/${resourceId}/quiz/manage/content/`)
        .then(response => {
            if (!response.ok) {
                return response.text().then(text => {
                    throw new Error(`Ошибка сервера (${response.status}): ${text}`);
                });
            }
            return response.text();
        })
        .then(html => {
            content.innerHTML = html;
            if (typeof initQuizManage === 'function') {
                initQuizManage(resourceId);
            } else {
                console.warn('initQuizManage не найдена – проверьте quizManageScript.js');
            }
        })
        .catch(err => {
            content.innerHTML = '<div style="text-align:center;padding:40px;color:red;">Ошибка загрузки</div>';
            console.error('Ошибка при загрузке контента теста:', err);
            alert('Не удалось загрузить редактор теста. ' + err.message);
        });
}

function closeQuizModal() {
    const modal = document.getElementById('quizManageModal');
    if (modal) {
        modal.classList.remove('show');
        document.body.classList.remove('no-scroll');
    }
}

document.addEventListener('click', function(e) {
    if (e.target.closest('#quizManageModal .modal-close')) {
        closeQuizModal();
    }
});

// ========== МОДАЛЬНОЕ ОКНО ДОБАВЛЕНИЯ МАТЕРИАЛА ==========
const materialModal = document.getElementById('lessonMaterialModal');
const materialDropZone = document.getElementById('materialDropZone');
const materialFileInput = document.getElementById('materialFileInput');
const browseFileLink = document.getElementById('browseFileLink');
const uploadProgressContainer = document.getElementById('uploadProgressContainer');
const uploadProgressBar = document.getElementById('uploadProgressBar');
const uploadProgressText = document.getElementById('uploadProgressText');
const resourcesList = document.getElementById('resourcesList');
const materialModalTitle = document.getElementById('materialModalTitle');
const dropZoneHint = document.getElementById('dropZoneHint');

function openMaterialModal(lessonId, type) {
    currentMaterialLessonId = lessonId;
    currentMaterialType = type;
    const typeNames = { image: 'изображение', video: 'видео', file: 'документ' };
    materialModalTitle.textContent = `Добавить ${typeNames[type] || 'материал'}`;
    dropZoneHint.textContent = type === 'image' ? 'Поддерживаются JPG, PNG, GIF' :
                              type === 'video' ? 'Поддерживаются MP4, AVI, MOV' :
                              'Поддерживаются PDF, DOC, XLS и др.';
    materialFileInput.accept = type === 'image' ? 'image/*' : type === 'video' ? 'video/*' : '.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt,.zip,.rar,.7z';
    materialFileInput.value = '';
    uploadProgressContainer.style.display = 'none';
    resourcesList.innerHTML = '<div class="empty-resources">Загрузка...</div>';
    materialModal.classList.add('show');
    loadResourcesForModal(lessonId);
    document.body.classList.add('no-scroll');
}

function closeMaterialModal() {
    materialModal.classList.remove('show');
    currentMaterialLessonId = null;
    currentMaterialType = null;
    document.body.classList.remove('no-scroll');
}

materialDropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    materialDropZone.classList.add('drag-over');
});
materialDropZone.addEventListener('dragleave', () => {
    materialDropZone.classList.remove('drag-over');
});
materialDropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    materialDropZone.classList.remove('drag-over');
    const files = e.dataTransfer.files;
    if (files.length) handleFiles(files);
});

browseFileLink.addEventListener('click', () => materialFileInput.click());
materialFileInput.addEventListener('change', () => {
    if (materialFileInput.files.length) handleFiles(materialFileInput.files);
});

function handleFiles(files) {
    const file = files[0];
    if (!file) return;
    if (file.size > 10 * 1024 * 1024 * 1024) {
        alert('Файл слишком большой. Максимальный размер 10 ГБ');
        return;
    }
    startUpload(file);
}

function startUpload(file) {
    if (isUploading) {
        alert('Подождите, файл уже загружается');
        return;
    }
    isUploading = true;
    uploadProgressContainer.style.display = 'block';
    uploadProgressBar.style.width = '0%';
    uploadProgressText.textContent = '0%';

    const formData = new FormData();
    formData.append('lesson_id', currentMaterialLessonId);
    formData.append('resource_type', currentMaterialType);
    formData.append('file', file);

    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/resource/create/', true);
    xhr.setRequestHeader('X-CSRFToken', getCsrfToken());

    xhr.upload.addEventListener('progress', (e) => {
        if (e.lengthComputable) {
            const percent = Math.round((e.loaded / e.total) * 100);
            uploadProgressBar.style.width = percent + '%';
            uploadProgressText.textContent = percent + '%';
        }
    });

    xhr.addEventListener('load', () => {
        isUploading = false;
        uploadProgressContainer.style.display = 'none';
        if (xhr.status >= 200 && xhr.status < 300) {
            try {
                const data = JSON.parse(xhr.responseText);
                if (data.success) {
                    loadResourcesForModal(currentMaterialLessonId);
                    updateLessonResourcesList(currentMaterialLessonId);
                    alert('Файл успешно загружен!');
                } else {
                    alert('Ошибка: ' + (data.error || 'Неизвестная ошибка'));
                }
            } catch (e) {
                alert('Ошибка обработки ответа сервера');
            }
        } else {
            alert('Ошибка сервера: ' + xhr.status);
        }
        materialFileInput.value = '';
    });

    xhr.addEventListener('error', () => {
        isUploading = false;
        uploadProgressContainer.style.display = 'none';
        alert('Ошибка сети при загрузке файла');
        materialFileInput.value = '';
    });

    xhr.send(formData);
}

function loadResourcesForModal(lessonId) {
    fetch(`/api/resource/list/?lesson_id=${lessonId}`)
        .then(r => r.json())
        .then(data => {
            const container = document.getElementById('resourcesList');
            if (!container) return;
            if (data.success && data.resources && data.resources.length) {
                container.innerHTML = data.resources.map(r => {
                    return `<div class="resource-item">
                        <span class="resource-icon">${escapeHtml(r.icon)}</span>
                        <a href="#" class="resource-link" data-resource='${JSON.stringify(r)}'>${escapeHtml(r.title)}</a>
                        <span class="resource-type">${escapeHtml(r.type_display)}</span>
                        <button class="btn-icon btn-sm btn-download" data-resource='${JSON.stringify(r)}' title="Скачать">📥</button>
                        <button class="btn-icon btn-sm" onclick="deleteResource(${r.id}, ${lessonId})" title="Удалить">🗑️</button>
                    </div>`;
                }).join('');
            } else {
                container.innerHTML = '<div class="empty-resources">📎 Нет материалов</div>';
            }
        })
        .catch(() => {
            container.innerHTML = '<div class="empty-resources">Ошибка загрузки</div>';
        });
}

// ========== УПРАВЛЕНИЕ УРОКАМИ ==========
document.getElementById('addLessonBtn').addEventListener('click', () => {
    if (unsavedLesson) {
        showUnsavedConfirm(() => addNewLessonTemplate());
    } else {
        addNewLessonTemplate();
    }
});

function addNewLessonTemplate() {
    const template = document.getElementById('lessonTemplate');
    const clone = template.content.cloneNode(true).querySelector('.lesson-card');
    const list = document.getElementById('lessonsList');
    const emptyMsg = document.getElementById('emptyLessonsMsg');
    if (emptyMsg) emptyMsg.remove();
    list.prepend(clone);

    clone.classList.add('editing');
    unsavedLesson = clone;

    document.getElementById('addLessonBtn').disabled = true;
    document.getElementById('addLessonBtn').style.opacity = '0.5';
    document.getElementById('addLessonBtn').style.cursor = 'not-allowed';

    const descContainer = clone.querySelector('.lesson-description-container');
    if (descContainer) descContainer.style.display = 'block';

    const titleInput = clone.querySelector('.lesson-title-input');
    if (titleInput) {
        titleInput.focus();
        titleInput.addEventListener('input', () => {
            updateCharCounter(titleInput, 150);
            validateTitle(titleInput);
            updateSaveBtn(clone);
        });
        updateCharCounter(titleInput, 150);
    }
    const descInput = clone.querySelector('.lesson-description-input');
    if (descInput) {
        descInput.addEventListener('input', () => updateCharCounter(descInput, 1000));
        updateCharCounter(descInput, 1000);
    }
    const saveBtn = clone.querySelector('.save-inline-btn');
    const cancelBtn = clone.querySelector('.cancel-inline-btn');
    if (saveBtn) saveBtn.addEventListener('click', () => saveInlineLesson(clone));
    if (cancelBtn) cancelBtn.addEventListener('click', () => cancelInlineLesson(clone));
    updateSaveBtn(clone);
}

function editLesson(lessonId) {
    if (unsavedLesson && unsavedLesson.dataset.lessonId != lessonId) {
        showUnsavedConfirm(() => doEditLesson(lessonId));
    } else {
        doEditLesson(lessonId);
    }
}

function doEditLesson(lessonId) {
    const card = document.querySelector(`.lesson-card[data-lesson-id="${lessonId}"]`);
    if (!card) return;

    const titleEl = document.getElementById(`lesson-title-${lessonId}`);
    const typeEl = document.getElementById(`lesson-type-${lessonId}`);
    const descEl = document.getElementById(`lesson-desc-${lessonId}`);

    const titleInput = card.querySelector('.lesson-title-input');
    const typeSelect = card.querySelector('.lesson-type-select');
    const descInput = card.querySelector('.lesson-description-input');

    if (titleEl && titleInput) titleInput.value = titleEl.textContent.trim();
    if (typeEl && typeSelect) {
        const typeClass = Array.from(typeEl.classList).find(c => ['video','article','quiz','assignment'].includes(c));
        typeSelect.value = typeClass || 'video';
    }

    // Загружаем описание в поле редактирования
    if (descInput && descEl) {
        descInput.value = descEl.innerText || '';
    }

    // ✅ Добавляем класс editing, чтобы блокировать сворачивание
    card.classList.add('editing');

    // Скрываем статичные элементы, показываем поля редактирования
    if (titleEl) titleEl.style.display = 'none';
    if (typeEl) typeEl.style.display = 'none';
    if (descEl) descEl.style.display = 'none';

    const titleGroup = card.querySelector('.lesson-title-edit-group');
    const typeGroup = card.querySelector('.lesson-type-edit-group');
    const descGroup = card.querySelector('.lesson-description-edit-group');
    if (titleGroup) titleGroup.style.display = 'flex';
    if (typeGroup) typeGroup.style.display = 'flex';
    if (descGroup) descGroup.style.display = 'flex';

    const descContainer = card.querySelector('.lesson-description-container');
    if (descContainer) descContainer.style.display = 'block';

    const actions = card.querySelector('.lesson-actions');
    const editActions = card.querySelector('.lesson-edit-actions');
    if (actions) actions.style.display = 'none';
    if (editActions) editActions.style.display = 'flex';

    const materialsWrapper = card.querySelector('.materials-btn-wrapper');
    if (materialsWrapper) {
        materialsWrapper.setAttribute('data-lesson-id', lessonId);
    }

    const resourcesWrapper = document.getElementById(`lesson-resources-${lessonId}`);
    if (resourcesWrapper) {
        resourcesWrapper.style.display = 'block';
        if (resourcesWrapper.getAttribute('data-loaded') !== 'true') {
            loadResourcesForLesson(lessonId, true);
            resourcesWrapper.setAttribute('data-loaded', 'true');
        } else {
            loadResourcesForLesson(lessonId, true);
        }
    }

    const collapseBtn = card.querySelector('.lesson-collapse-btn');
    if (collapseBtn) {
        collapseBtn.style.display = 'none';
    }

    if (titleInput) {
        updateCharCounter(titleInput, 150);
        validateTitle(titleInput);
        titleInput.addEventListener('input', () => {
            updateCharCounter(titleInput, 150);
            validateTitle(titleInput);
            updateSaveBtn(card);
        });
        titleInput.focus();
    }
    if (descInput) {
        updateCharCounter(descInput, 1000);
        descInput.addEventListener('input', () => updateCharCounter(descInput, 1000));
    }

    const saveBtn = card.querySelector('.save-inline-btn');
    const cancelBtn = card.querySelector('.cancel-inline-btn');
    if (saveBtn) saveBtn.addEventListener('click', () => saveInlineLesson(card), { once: true });
    if (cancelBtn) cancelBtn.addEventListener('click', () => cancelInlineLesson(card), { once: true });

    updateSaveBtn(card);
    unsavedLesson = card;

    const arrowIcon = document.getElementById(`lesson-arrow-${lessonId}`);
    if (arrowIcon) {
        arrowIcon.classList.add('rotated');
    }
}

function updateCharCounter(input, max) {
    let feedback = null;
    if (input.classList.contains('lesson-title-input')) {
        feedback = input.closest('.lesson-card').querySelector('.title-feedback');
    } else if (input.classList.contains('lesson-description-input')) {
        feedback = input.closest('.lesson-card').querySelector('.desc-feedback');
    }
    if (!feedback) return;
    const counter = feedback.querySelector('.char-counter');
    if (!counter) return;
    const len = input.value.length;
    counter.textContent = `${len}/${max}`;
    counter.classList.toggle('warning', len > max);
}

function validateTitle(input) {
    const warning = input.closest('.lesson-card').querySelector('.warning-message');
    if (!warning) return true;
    const val = input.value.trim();
    if (!val) {
        warning.textContent = '❌ Название обязательно';
        warning.style.display = 'block';
        input.classList.add('error');
        return false;
    } else if (val.length > 150) {
        warning.textContent = '❌ Слишком длинное название';
        warning.style.display = 'block';
        input.classList.add('error');
        return false;
    } else {
        warning.style.display = 'none';
        input.classList.remove('error');
        return true;
    }
}

function updateSaveBtn(card) {
    const saveBtn = card.querySelector('.save-inline-btn');
    const titleInput = card.querySelector('.lesson-title-input');
    if (saveBtn && titleInput) saveBtn.disabled = !validateTitle(titleInput);
}

async function saveInlineLesson(card) {
    const courseId = document.getElementById('courseId').value;
    const titleInput = card.querySelector('.lesson-title-input');
    if (!validateTitle(titleInput)) return;
    const title = titleInput.value.trim();
    const lessonType = card.querySelector('.lesson-type-select')?.value || 'video';
    const description = card.querySelector('.lesson-description-input')?.value || '';
    const lessonId = card.dataset.lessonId;
    const url = lessonId ? '/api/lesson/update/' : '/api/lesson/create/';
    const body = lessonId ?
        JSON.stringify({ lesson_id: lessonId, title, lesson_type: lessonType, description }) :
        JSON.stringify({ course_id: parseInt(courseId), title, lesson_type: lessonType, description, order: 0, is_free: false });
    try {
        const res = await fetch(url, { method: 'POST', headers: { 'X-CSRFToken': getCsrfToken(), 'Content-Type': 'application/json' }, body });
        const data = await res.json();
        if (data.success) {
            unsavedLesson = null;
            window.location.reload();
        } else { alert('Ошибка: ' + data.error); }
    } catch (e) { alert('Ошибка соединения'); }
}

function cancelInlineLesson(card) {
    const lessonId = card.dataset.lessonId;
    if (lessonId) {
        const titleEl = document.getElementById(`lesson-title-${lessonId}`);
        const typeEl = document.getElementById(`lesson-type-${lessonId}`);
        const descEl = document.getElementById(`lesson-desc-${lessonId}`);
        if (titleEl) titleEl.style.display = '';
        if (typeEl) typeEl.style.display = '';
        if (descEl) descEl.style.display = '';

        const collapseBtn = card.querySelector('.lesson-collapse-btn');
        if (collapseBtn) {
            collapseBtn.style.display = '';
        }

        const resourcesWrapper = document.getElementById(`lesson-resources-${lessonId}`);
        if (resourcesWrapper) {
            resourcesWrapper.style.display = 'none';
            resourcesWrapper.setAttribute('data-loaded', 'false');
        }

        const arrowIcon = document.getElementById(`lesson-arrow-${lessonId}`);
        if (arrowIcon) {
            arrowIcon.classList.remove('rotated');
        }
    }
    const titleGroup = card.querySelector('.lesson-title-edit-group');
    const typeGroup = card.querySelector('.lesson-type-edit-group');
    const descGroup = card.querySelector('.lesson-description-edit-group');
    if (titleGroup) titleGroup.style.display = 'none';
    if (typeGroup) typeGroup.style.display = 'none';
    if (descGroup) descGroup.style.display = 'none';
    const actions = card.querySelector('.lesson-actions');
    const editActions = card.querySelector('.lesson-edit-actions');
    if (actions) actions.style.display = '';
    if (editActions) editActions.style.display = 'none';
    card.classList.remove('editing');
    if (!lessonId) {
        card.remove();
        if (!document.querySelector('.lesson-card')) {
            document.getElementById('lessonsList').innerHTML = '<div class="empty-lessons"><p>📚 Уроки пока не добавлены</p></div>';
        }
    }
    unsavedLesson = null;

    document.getElementById('addLessonBtn').disabled = false;
    document.getElementById('addLessonBtn').style.opacity = '1';
    document.getElementById('addLessonBtn').style.cursor = 'pointer';
}

// ========== СВОРАЧИВАНИЕ УРОКА ==========
function toggleLessonResources(lessonId) {
    if (!lessonId) return;
    const w = document.getElementById(`lesson-resources-${lessonId}`);
    const a = document.getElementById(`lesson-arrow-${lessonId}`);
    if (!w) return;
    const isHidden = w.style.display === 'none' || w.style.display === '';
    w.style.display = isHidden ? 'block' : 'none';
    if (a) a.classList.toggle('rotated', isHidden);
    if (isHidden && w.getAttribute('data-loaded') !== 'true') {
        loadResourcesForLesson(lessonId);
        w.setAttribute('data-loaded', 'true');
    }
}

// ========== ЗАГРУЗКА РЕСУРСОВ ДЛЯ УРОКА ==========
function loadResourcesForLesson(lessonId, editable = false) {
    const container = document.getElementById(`resources-list-${lessonId}`);
    if (!container) return;
    fetch(`/api/resource/list/?lesson_id=${lessonId}`)
        .then(r => r.json())
        .then(data => {
            if (data.success && data.resources && data.resources.length) {
                container.innerHTML = data.resources.map(r => {
                    const deleteBtn = editable 
                        ? `<button class="btn-icon btn-sm" onclick="deleteResource(${r.id}, ${lessonId})" title="Удалить">🗑️</button>`
                        : '';
                    return `<div class="resource-item">
                        <span class="resource-icon">${escapeHtml(r.icon)}</span>
                        <a href="#" class="resource-link" data-resource='${JSON.stringify(r)}'>${escapeHtml(r.title)}</a>
                        <span class="resource-type">${escapeHtml(r.type_display)}</span>
                        <button class="btn-icon btn-sm btn-download" data-resource='${JSON.stringify(r)}' title="Скачать">📥</button>
                        ${deleteBtn}
                    </div>`;
                }).join('');
            } else {
                container.innerHTML = '<div class="empty-resources">📎 Нет материалов</div>';
            }
        })
        .catch(() => {
            container.innerHTML = '<div class="empty-resources">Ошибка загрузки</div>';
        });
}

function updateLessonResourcesList(lessonId) {
    const list = document.getElementById(`resources-list-${lessonId}`);
    if (!list) return;
    fetch(`/api/resource/list/?lesson_id=${lessonId}`)
        .then(r => r.json())
        .then(data => {
            if (data.success && data.resources && data.resources.length) {
                list.innerHTML = data.resources.map(r => {
                    return `<div class="resource-item">
                        <span class="resource-icon">${escapeHtml(r.icon)}</span>
                        <a href="#" class="resource-link" data-resource='${JSON.stringify(r)}'>${escapeHtml(r.title)}</a>
                        <span class="resource-type">${escapeHtml(r.type_display)}</span>
                        <button class="btn-icon btn-sm btn-download" data-resource='${JSON.stringify(r)}' title="Скачать">📥</button>
                    </div>`;
                }).join('');
            } else {
                list.innerHTML = '<div class="empty-resources">📎 Нет материалов</div>';
            }
            updateStatsCount();
        });
}

function updateStatsCount() {
    setTimeout(() => {
        let total = 0;
        document.querySelectorAll('.lesson-card .resources-list').forEach(list => {
            total += list.querySelectorAll('.resource-item').length;
        });
        const el = document.getElementById('totalLessonsCount');
        if (el) el.textContent = total;
    }, 300);
}

// ========== УДАЛЕНИЕ МАТЕРИАЛА ==========
let resourceToDeleteId = null;
let resourceLessonId = null;

function deleteResource(id, lessonId) {
    resourceToDeleteId = id;
    resourceLessonId = lessonId || currentMaterialLessonId;
    document.getElementById('deleteResourceModal').classList.add('show');
}
function closeDeleteResourceModal() {
    document.getElementById('deleteResourceModal').classList.remove('show');
    resourceToDeleteId = null;
    resourceLessonId = null;
}
async function confirmDeleteResource() {
    if (!resourceToDeleteId) return;
    try {
        const res = await fetch('/api/resource/delete/', {
            method: 'POST',
            headers: { 'X-CSRFToken': getCsrfToken(), 'Content-Type': 'application/json' },
            body: JSON.stringify({ resource_id: resourceToDeleteId })
        });
        const data = await res.json();
        if (data.success) {
            if (resourceLessonId) {
                loadResourcesForLesson(resourceLessonId, unsavedLesson ? true : false);
                loadResourcesForModal(resourceLessonId);
                updateStatsCount();
            }
        } else {
            alert('Ошибка при удалении: ' + (data.error || ''));
        }
    } catch (e) { alert('Ошибка соединения'); }
    closeDeleteResourceModal();
}

// ========== СКАЧИВАНИЕ ==========
function downloadResource(r) {
    if (!r) { alert('Материал недоступен'); return; }
    if (r.resource_type === 'link') {
        window.open(r.url, '_blank');
    } else {
        const a = document.createElement('a');
        a.href = r.file_url || r.url;
        a.download = r.title || 'download';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
    }
}

// ========== ОТКРЫТИЕ РЕСУРСА (клик по названию) ==========
function openResource(r) {
    if (!r) { alert('Материал недоступен'); return; }
    if (r.resource_type === 'link') {
        window.open(r.url, '_blank');
    } else {
        window.open(r.file_url || r.url, '_blank');
    }
}

// ========== УДАЛЕНИЕ УРОКА ==========
let lessonToDeleteId = null;
function deleteLesson(lessonId) {
    lessonToDeleteId = lessonId;
    document.getElementById('deleteLessonTitle').textContent = document.getElementById(`lesson-title-${lessonId}`)?.textContent || 'урок';
    document.getElementById('deleteLessonModal').classList.add('show');
}
function closeDeleteLessonModal() { document.getElementById('deleteLessonModal').classList.remove('show'); }
function confirmDeleteLesson() {
    if (!lessonToDeleteId) return;
    fetch('/api/lesson/delete/', { method: 'POST', headers: { 'X-CSRFToken': getCsrfToken(), 'Content-Type': 'application/json' }, body: JSON.stringify({ lesson_id: lessonToDeleteId }) })
        .then(r => r.json()).then(data => { if (data.success) window.location.reload(); else alert('Ошибка'); });
}

// ========== УДАЛЕНИЕ КУРСА ==========
function confirmDeleteCourse(event) {
    event.preventDefault();
    const url = document.getElementById('deleteCourseBtn').dataset.deleteUrl;
    if (!url) return;
    document.getElementById('deleteLessonTitle').textContent = 'этот курс';
    document.getElementById('deleteLessonModal').classList.add('show');
    const confirmBtn = document.getElementById('confirmDeleteBtn');
    const oldHandler = confirmBtn.onclick;
    confirmBtn.onclick = function() { window.location.href = url; };
    const closeModal = () => {
        confirmBtn.onclick = oldHandler;
        document.getElementById('deleteLessonModal').classList.remove('show');
    };
    document.querySelector('#deleteLessonModal .modal-close').onclick = closeModal;
    document.querySelector('#deleteLessonModal .btn-secondary').onclick = closeModal;
}

// ========== ПОДТВЕРЖДЕНИЕ НЕСОХРАНЁННЫХ ИЗМЕНЕНИЙ ==========
let confirmCallback = null;
function showUnsavedConfirm(callback) { confirmCallback = callback; document.getElementById('unsavedConfirmModal').style.display = 'flex'; }
document.getElementById('confirmSaveBtn').onclick = async () => { if (unsavedLesson) await saveInlineLesson(unsavedLesson); closeConfirm(); };
document.getElementById('confirmDiscardBtn').onclick = () => { if (unsavedLesson) cancelInlineLesson(unsavedLesson); closeConfirm(); };
document.getElementById('confirmCancelBtn').onclick = () => closeConfirm();
function closeConfirm() { document.getElementById('unsavedConfirmModal').style.display = 'none'; if (confirmCallback) { confirmCallback(); confirmCallback = null; } }
window.addEventListener('beforeunload', e => { if (unsavedLesson) { e.preventDefault(); e.returnValue = ''; } });

// ========== ГЛОБАЛЬНЫЙ ОБРАБОТЧИК КЛИКОВ ПО НАЗВАНИЯМ И КНОПКАМ СКАЧИВАНИЯ ==========
document.addEventListener('click', function(e) {
    const link = e.target.closest('.resource-link');
    if (link) {
        e.preventDefault();
        try {
            const r = JSON.parse(link.getAttribute('data-resource'));
            if (r.resource_type === 'quiz') {
                openQuizModal(r.id);
            } else {
                openResource(r);
            }
        } catch (err) {
            console.error('Ошибка при открытии ресурса:', err);
        }
        return;
    }

    const downloadBtn = e.target.closest('.btn-download');
    if (downloadBtn) {
        e.preventDefault();
        try {
            const r = JSON.parse(downloadBtn.getAttribute('data-resource'));
            downloadResource(r);
        } catch (err) {
            console.error('Ошибка при скачивании ресурса:', err);
        }
        return;
    }
});

// ========== ИНИЦИАЛИЗАЦИЯ ==========
document.addEventListener('DOMContentLoaded', () => {
    renderTags();
    document.getElementById('confirmDeleteBtn')?.addEventListener('click', confirmDeleteLesson);
    document.getElementById('confirmDeleteResourceBtn')?.addEventListener('click', confirmDeleteResource);

    const deleteCourseBtn = document.getElementById('deleteCourseBtn');
    if (deleteCourseBtn) deleteCourseBtn.addEventListener('click', confirmDeleteCourse);

    document.querySelectorAll('.lesson-card[data-lesson-id]').forEach(card => {
        const lessonId = card.dataset.lessonId;
        if (lessonId) {
            const resourcesWrapper = document.getElementById(`lesson-resources-${lessonId}`);
            if (resourcesWrapper) {
                loadResourcesForLesson(lessonId);
                resourcesWrapper.setAttribute('data-loaded', 'true');
            }
        }
    });
    updateStatsCount();

    // ===== ОБРАБОТЧИК КЛИКА ДЛЯ СВОРАЧИВАНИЯ УРОКА =====
    document.getElementById('lessonsList').addEventListener('click', function(e) {
        const card = e.target.closest('.lesson-card');
        if (!card) return;

        // Если клик по интерактивным элементам – игнорируем
        if (e.target.closest('button') || e.target.closest('a') || e.target.closest('input') || e.target.closest('select') || e.target.closest('textarea')) {
            return;
        }

        // Если урок в режиме редактирования – не сворачиваем
        if (card.classList.contains('editing')) {
            return;
        }

        const lessonId = card.dataset.lessonId;
        if (lessonId) {
            toggleLessonResources(lessonId);
        }
    });
});

function escapeHtml(str) { if (!str) return ''; return str.replace(/[&<>]/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[m])); }