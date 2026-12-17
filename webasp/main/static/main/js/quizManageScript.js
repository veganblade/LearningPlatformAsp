// ============================================================
// quizManageScript.js (исправленное перетаскивание + авто-расширение + синхронная очистка опций + очистка pending)
// ============================================================

function getCsrfToken() {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, 10) === 'csrftoken=') {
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

let tempIdCounter = 0;
function getTempId() {
    return `temp_${++tempIdCounter}_${Date.now()}`;
}

function showMessageModal(title, message, type = 'info') {
    const existing = document.getElementById('quizMessageModal');
    if (existing) existing.remove();

    const modal = document.createElement('div');
    modal.id = 'quizMessageModal';
    modal.className = 'modal show';
    modal.style.display = 'flex';
    modal.style.position = 'fixed';
    modal.style.inset = '0';
    modal.style.zIndex = '13000';
    modal.style.alignItems = 'center';
    modal.style.justifyContent = 'center';
    modal.style.padding = '24px';
    modal.style.background = 'rgba(0,0,0,0.82)';
    modal.style.backdropFilter = 'blur(4px)';

    let icon = 'ℹ️';
    let color = 'var(--accent)';
    if (type === 'success') {
        icon = '✅';
        color = 'var(--success)';
    } else if (type === 'error') {
        icon = '❌';
        color = 'var(--danger)';
    } else if (type === 'warning') {
        icon = '⚠️';
        color = 'var(--warning)';
    }

    modal.innerHTML = `
        <div class="modal-content" style="max-width: 500px; width: 100%; padding: 28px; border-radius: 24px; background: var(--bg-surface); border: 1px solid var(--border-soft); box-shadow: var(--shadow-strong);">
            <div class="modal-header" style="margin-bottom: 16px;">
                <h3 style="display: flex; align-items: center; gap: 8px; font-family: var(--font-family-heading); font-size: var(--font-size-section); font-weight: var(--font-weight-bold); color: var(--text-main); margin: 0;">
                    <span style="color: ${color};">${icon}</span>
                    ${title}
                </h3>
                <button class="modal-close" onclick="document.getElementById('quizMessageModal').remove()" style="background: rgba(var(--brand-dark-rgb),0.14); border: 1px solid var(--border-soft); color: var(--text-main); width: 40px; height: 40px; border-radius: 12px; font-size: 1.5rem; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; transition: all 0.25s ease; flex-shrink: 0;">×</button>
            </div>
            <div class="modal-body" style="margin-bottom: 24px;">
                <p style="margin: 0; font-size: var(--font-size-body); color: var(--text-muted); line-height: 1.6;">${message}</p>
            </div>
            <div class="modal-actions" style="display: flex; gap: 10px; justify-content: flex-end;">
                <button class="btn btn-primary" onclick="document.getElementById('quizMessageModal').remove()" style="min-height: 44px; padding: 10px 24px; border-radius: 12px; font-weight: 600; border: none; cursor: pointer; background: var(--gradient-brand); color: #fff; transition: all 0.3s ease;">ОК</button>
            </div>
        </div>
    `;

    document.body.appendChild(modal);
}

// --- Функция очистки всех опций вопроса (синхронная) ---
async function clearQuestionOptions(questionId) {
    try {
        const res = await fetch(`/api/quiz/question/${questionId}/clear_options/`, {
            method: 'POST',
            headers: { 'X-CSRFToken': getCsrfToken() }
        });
        const data = await res.json();
        return data.success;
    } catch (err) {
        console.error('Ошибка очистки опций:', err);
        return false;
    }
}

function initQuizManage(resourceId) {
    const saveDescBtn = document.getElementById('saveDescriptionBtn');
    if (!saveDescBtn) {
        console.error('Кнопка сохранения не найдена');
        return;
    }
    const lessonId = saveDescBtn.dataset.lessonId;
    if (!lessonId) {
        console.error('lessonId не найден');
        return;
    }

    const pendingActions = [];
    let hasImageChange = false;
    let hasOrderChange = false;

    window._quizSetOrderChange = function(val) {
        hasOrderChange = val;
    };
    window._quizAddPendingAction = function(action) {
        pendingActions.push(action);
    };

    // Функция для очистки pending-действий для конкретного вопроса
    function clearPendingForQuestion(questionId) {
        const qId = parseInt(questionId);
        for (let i = pendingActions.length - 1; i >= 0; i--) {
            const action = pendingActions[i];
            if (action.questionId === qId || action.questionId === questionId) {
                pendingActions.splice(i, 1);
            }
        }
    }

    const descTextarea = document.getElementById('id_description');
    if (descTextarea) {
        const counter = document.querySelector('#quizManageContent .char-counter');
        const warning = document.querySelector('#quizManageContent .warning-message');
        const maxChars = 250;

        function updateCharCounterLocal() {
            const len = descTextarea.value.length;
            if (counter) {
                counter.textContent = `${len}/${maxChars}`;
                counter.classList.toggle('warning', len > maxChars);
            }
            if (warning) {
                if (len > maxChars) {
                    warning.textContent = '❌ Превышен лимит символов';
                    warning.style.display = 'block';
                } else {
                    warning.style.display = 'none';
                }
            }
        }

        function autoResizeTextarea() {
            descTextarea.style.height = 'auto';
            descTextarea.style.height = Math.min(descTextarea.scrollHeight, 200) + 'px';
        }

        autoResizeTextarea();
        updateCharCounterLocal();

        descTextarea.addEventListener('input', function () {
            autoResizeTextarea();
            updateCharCounterLocal();
            descTextarea.classList.toggle('error', descTextarea.value.length > maxChars);
        });
    }

    saveDescBtn.addEventListener('click', async function (event) {
        event.stopPropagation();
        // 1. Сохраняем описание
        const formData = new FormData();
        formData.append('description', descTextarea ? descTextarea.value : '');
        formData.append('csrfmiddlewaretoken', getCsrfToken());

        try {
            const descRes = await fetch(`/teacher/lesson/${lessonId}/quiz/`, {
                method: 'POST',
                headers: { 'X-CSRFToken': getCsrfToken(), 'X-Requested-With': 'XMLHttpRequest' },
                body: formData
            });
            const descData = await descRes.json();
            if (!descData.success) {
                showMessageModal('Ошибка', 'Ошибка сохранения описания: ' + JSON.stringify(descData.errors || descData.error), 'error');
                return;
            }
        } catch (e) {
            showMessageModal('Ошибка', 'Ошибка соединения при сохранении описания', 'error');
            return;
        }

        // 2. Обрабатываем остальные изменения (если есть)
        const hasOtherChanges = pendingActions.length > 0 || hasImageChange;

        if (hasOtherChanges) {
            if (pendingActions.length > 0) {
                const createActions = pendingActions.filter(a => a.type === 'createOption');
                const otherActions = pendingActions.filter(a => a.type !== 'createOption');
                const idMap = {};

                for (const action of createActions) {
                    try {
                        const realQuestionId = action.questionId;
                        const res = await fetch(`/api/quiz/option/add/${realQuestionId}/`, {
                            method: 'POST',
                            headers: { 'X-CSRFToken': getCsrfToken(), 'Content-Type': 'application/json' },
                            body: JSON.stringify({ text: action.text, is_correct: action.isCorrect })
                        });
                        const data = await res.json();
                        if (data.success) {
                            idMap[action.tempId] = data.option_id;
                        } else {
                            showMessageModal('Ошибка', 'Ошибка создания варианта', 'error');
                            return;
                        }
                    } catch (e) {
                        showMessageModal('Ошибка', 'Ошибка соединения при создании варианта', 'error');
                        return;
                    }
                }

                document.querySelectorAll('[data-option-id^="temp_"]').forEach(el => {
                    const oldId = el.dataset.optionId;
                    if (idMap[oldId]) {
                        el.dataset.optionId = idMap[oldId];
                        el.querySelectorAll('[data-option-id]').forEach(child => child.dataset.optionId = idMap[oldId]);
                    }
                });

                otherActions.forEach(action => {
                    if (action.optionId && action.optionId.startsWith('temp_') && idMap[action.optionId]) {
                        action.optionId = idMap[action.optionId];
                    }
                });

                for (const action of otherActions) {
                    try {
                        switch (action.type) {
                            case 'updateQuestion':
                                await fetch('/api/quiz/question/update/', {
                                    method: 'POST',
                                    headers: { 'X-CSRFToken': getCsrfToken(), 'Content-Type': 'application/json' },
                                    body: JSON.stringify({ question_id: action.questionId, [action.field]: action.value })
                                });
                                break;
                            case 'updateOption':
                                await fetch('/api/quiz/option/update/', {
                                    method: 'POST',
                                    headers: { 'X-CSRFToken': getCsrfToken(), 'Content-Type': 'application/json' },
                                    body: JSON.stringify({ option_id: action.optionId, [action.field]: action.value })
                                });
                                break;
                            case 'deleteQuestion':
                                await fetch(`/api/quiz/question/${action.questionId}/delete/`, {
                                    method: 'POST',
                                    headers: { 'X-CSRFToken': getCsrfToken() }
                                });
                                break;
                            case 'deleteOption':
                                await fetch(`/api/quiz/option/${action.optionId}/delete/`, {
                                    method: 'POST',
                                    headers: { 'X-CSRFToken': getCsrfToken() }
                                });
                                break;
                        }
                    } catch (e) {
                        showMessageModal('Ошибка', 'Ошибка при сохранении изменений', 'error');
                        return;
                    }
                }
            }
        }

        // 3. ВСЕГДА синхронизируем порядок вопросов
        await syncQuestionsOrder(lessonId);

        // 4. Очищаем флаги и выводим сообщение
        pendingActions.length = 0;
        hasImageChange = false;
        hasOrderChange = false;

        if (!hasOtherChanges && !hasOrderChange) {
            showMessageModal('Информация', 'Нет изменений для сохранения', 'info');
        } else {
            const messages = [];
            if (hasOtherChanges) messages.push('изменения');
            if (hasOrderChange) messages.push('порядок вопросов');
            const msg = messages.join(' и ');
            showMessageModal('Успех', `${msg.charAt(0).toUpperCase() + msg.slice(1)} сохранены`, 'success');
        }
    });

    async function syncQuestionsOrder(lessonId) {
        const container = document.getElementById('questionsContainer');
        if (!container) return;
        const questionItems = container.querySelectorAll('.question-item');
        if (questionItems.length === 0) return;
        const order = Array.from(questionItems).map(item => item.dataset.questionId);
        try {
            await fetch('/api/quiz/questions/reorder/', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': getCsrfToken(),
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ lesson_id: lessonId, questions: order })
            });
        } catch (e) {
            console.error('Ошибка синхронизации порядка:', e);
        }
    }

    const addQuestionBtn = document.getElementById('addQuestionBtn');
    if (addQuestionBtn) {
        addQuestionBtn.addEventListener('click', function () {
            const lessonId = this.dataset.lessonId;
            if (!lessonId) {
                showMessageModal('Ошибка', 'ID урока не найден', 'error');
                return;
            }

            fetch(`/api/quiz/question/add/${lessonId}/`, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': getCsrfToken(),
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    text: 'Новый вопрос',
                    question_type: 'single',
                    order: 0
                })
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    const realId = data.question_id;
                    const questionHtml = `
                        <div class="question-item" draggable="true" data-question-id="${realId}">
                            <div class="question-header">
                                <textarea class="question-text" data-question-id="${realId}" placeholder="Текст вопроса" rows="1">Новый вопрос</textarea>
                                <span class="select-wrapper">
                                    <select class="question-type" data-question-id="${realId}">
                                        <option value="single" selected>Один вариант</option>
                                        <option value="multiple">Несколько вариантов</option>
                                        <option value="text">Текстовый ответ</option>
                                    </select>
                                </span>
                                <button class="btn-icon delete-question-btn" title="Удалить вопрос">🗑️</button>
                            </div>
                            <div class="question-image-section">
                                <div class="question-image-upload">
                                    <input type="file" accept="image/*" class="question-image-input" data-question-id="${realId}" style="display:none;">
                                    <button type="button" class="btn btn-sm btn-secondary upload-question-image-btn" data-question-id="${realId}">📷 Добавить изображение</button>
                                </div>
                            </div>
                            <div class="options-container">
                                <div class="options-stripe"></div>
                                <div class="options-list-wrapper">
                                    <button class="btn btn-sm add-option-btn" data-question-id="${realId}">+ Добавить вариант</button>
                                    <div class="options-list"></div>
                                </div>
                            </div>
                        </div>
                    `;
                    const tempDiv = document.createElement('div');
                    tempDiv.innerHTML = questionHtml;
                    const newQuestion = tempDiv.firstElementChild;
                    const container = document.getElementById('questionsContainer');
                    container.appendChild(newQuestion);

                    bindQuestionEvents(newQuestion, lessonId);
                    const qText = newQuestion.querySelector('.question-text');
                    if (qText) {
                        autoResizeTextareaElement(qText);
                        setTimeout(() => autoResizeTextareaElement(qText), 0);
                    }
                    qText?.focus();
                } else {
                    showMessageModal('Ошибка', 'Ошибка создания вопроса: ' + (data.error || ''), 'error');
                }
            })
            .catch(err => {
                showMessageModal('Ошибка', 'Ошибка сети при создании вопроса', 'error');
                console.error(err);
            });
        });
    }

    // --- Авто-расширение textarea ---
    function autoResizeTextareaElement(el) {
        if (!el) return;
        el.style.height = 'auto';
        el.style.height = el.scrollHeight + 'px';
    }

    function bindQuestionEvents(questionItem, lessonId) {
        const deleteBtn = questionItem.querySelector('.delete-question-btn');
        if (deleteBtn) {
            deleteBtn.onclick = function () {
                const questionId = questionItem.dataset.questionId;
                window._quizAddPendingAction({ type: 'deleteQuestion', questionId });
                questionItem.remove();
            };
        }

        const questionTextInput = questionItem.querySelector('.question-text');
        if (questionTextInput) {
            questionTextInput.addEventListener('input', function () {
                autoResizeTextareaElement(this);
            });
            setTimeout(() => autoResizeTextareaElement(questionTextInput), 0);

            questionTextInput.addEventListener('blur', function () {
                const questionId = questionItem.dataset.questionId;
                const newValue = this.value;
                window._quizAddPendingAction({ type: 'updateQuestion', questionId, field: 'text', value: newValue });
            });
            questionTextInput.addEventListener('keypress', function (e) {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.blur();
                }
            });
        }

        const typeSelect = questionItem.querySelector('.question-type');
        if (typeSelect) {
            typeSelect.addEventListener('change', async function () {
                const questionId = questionItem.dataset.questionId;
                const newType = this.value;

                // 1. Очищаем все pending действия для этого вопроса
                clearPendingForQuestion(questionId);

                // 2. Удаляем все опции на сервере (дожидаемся)
                const success = await clearQuestionOptions(questionId);
                if (!success) {
                    showMessageModal('Ошибка', 'Не удалось очистить старые варианты ответов', 'error');
                    return;
                }

                // 3. Обновляем тип вопроса в pendingActions
                window._quizAddPendingAction({ type: 'updateQuestion', questionId, field: 'question_type', value: newType });

                // 4. Полностью перерисовываем контейнер вариантов (пустой)
                const oldContainer = questionItem.querySelector('.options-container');
                if (oldContainer) oldContainer.remove();
                const containerDiv = document.createElement('div');
                containerDiv.className = 'options-container';
                if (newType !== 'text') {
                    containerDiv.innerHTML = `
                        <div class="options-stripe"></div>
                        <div class="options-list-wrapper">
                            <button class="btn btn-sm add-option-btn" data-question-id="${questionId}">+ Добавить вариант</button>
                            <div class="options-list"></div>
                        </div>
                    `;
                } else {
                    containerDiv.innerHTML = `
                        <div class="options-stripe"></div>
                        <div class="options-list-wrapper">
                            <button class="btn btn-sm add-text-option-btn" data-question-id="${questionId}">+ Добавить правильный ответ</button>
                            <div class="options-list">
                                <div class="empty-text-options" style="color:var(--text-muted); padding:8px 0; font-style:italic;">Нет правильных ответов</div>
                            </div>
                        </div>
                    `;
                }
                questionItem.appendChild(containerDiv);

                // Привязываем события к новым кнопкам
                const addBtn = containerDiv.querySelector('.add-option-btn');
                if (addBtn) {
                    addBtn.onclick = function () {
                        const qId = questionItem.dataset.questionId;
                        const optionsList = questionItem.querySelector('.options-list');
                        if (!optionsList) return;
                        const existingOptions = optionsList.querySelectorAll('.option-item');
                        const nextNumber = existingOptions.length + 1;
                        const optionText = `Вариант ${nextNumber}`;
                        const questionType = questionItem.querySelector('.question-type').value;
                        const tempId = getTempId();
                        const inputType = questionType === 'single' ? 'radio' : 'checkbox';
                        const nameAttr = questionType === 'single' ? `name="question_${qId}"` : '';
                        const newOptionHtml = `
                            <div class="option-item" data-option-id="${tempId}">
                                <input type="${inputType}" ${nameAttr} class="option-correct-${inputType}" data-option-id="${tempId}">
                                <span class="option-text-wrapper">
                                    <input type="text" class="option-text" value="${escapeHtml(optionText)}" data-option-id="${tempId}" placeholder="Вариант ответа">
                                </span>
                                <button class="btn-icon delete-option-btn" title="Удалить">✕</button>
                            </div>`;
                        const tempDiv = document.createElement('div');
                        tempDiv.innerHTML = newOptionHtml;
                        const newOption = tempDiv.firstElementChild;
                        optionsList.appendChild(newOption);
                        bindOptionEvents(newOption, questionItem);
                        const input = newOption.querySelector('.option-text');
                        if (input) {
                            input.focus();
                            input.select();
                        }
                        window._quizAddPendingAction({ type: 'createOption', tempId, questionId: qId, text: optionText, isCorrect: false });
                    };
                }
                const addTextBtn = containerDiv.querySelector('.add-text-option-btn');
                if (addTextBtn) {
                    addTextBtn.onclick = function () {
                        const qId = questionItem.dataset.questionId;
                        const optionsList = questionItem.querySelector('.options-list');
                        if (!optionsList) return;
                        const emptyMsg = optionsList.querySelector('.empty-text-options');
                        if (emptyMsg) emptyMsg.remove();
                        const tempId = getTempId();
                        const newOptionHtml = `
                            <div class="option-item text-option-item" data-option-id="${tempId}">
                                <input type="text" class="option-text text-answer-value" 
                                       value="" data-option-id="${tempId}" 
                                       placeholder="Правильный ответ (вариант)">
                                <button class="btn-icon delete-option-btn" title="Удалить">✕</button>
                            </div>`;
                        const tempDiv = document.createElement('div');
                        tempDiv.innerHTML = newOptionHtml;
                        const newOption = tempDiv.firstElementChild;
                        optionsList.appendChild(newOption);
                        bindOptionEvents(newOption, questionItem);
                        const input = newOption.querySelector('.option-text');
                        if (input) input.focus();
                        window._quizAddPendingAction({ type: 'createOption', tempId, questionId: qId, text: '', isCorrect: true });
                    };
                }
            });
        }

        const uploadBtn = questionItem.querySelector('.upload-question-image-btn');
        const fileInput = questionItem.querySelector('.question-image-input');
        if (uploadBtn && fileInput) {
            uploadBtn.onclick = function () {
                fileInput.click();
            };
            fileInput.onchange = function () {
                const questionId = questionItem.dataset.questionId;
                const file = this.files[0];
                if (!file) return;
                const formData = new FormData();
                formData.append('image', file);
                fetch(`/api/quiz/question/${questionId}/upload_image/`, {
                    method: 'POST',
                    headers: { 'X-CSRFToken': getCsrfToken() },
                    body: formData
                })
                .then(res => res.json())
                .then(data => {
                    if (data.success) {
                        const oldWrapper = questionItem.querySelector('.question-image-wrapper');
                        if (oldWrapper) oldWrapper.remove();
                        const wrapper = document.createElement('div');
                        wrapper.className = 'question-image-wrapper';
                        wrapper.innerHTML = `
                            <img src="${data.image_url}" alt="Изображение вопроса" class="question-image-preview">
                            <button type="button" class="remove-question-image-btn" data-question-id="${questionId}" title="Удалить изображение">✕</button>
                        `;
                        const imageSection = questionItem.querySelector('.question-image-section');
                        imageSection.insertBefore(wrapper, imageSection.querySelector('.question-image-upload'));
                        wrapper.querySelector('.remove-question-image-btn').onclick = function () {
                            removeQuestionImage(questionId, questionItem);
                        };
                        hasImageChange = true;
                    } else {
                        showMessageModal('Ошибка', 'Ошибка загрузки изображения', 'error');
                    }
                })
                .catch(err => console.error(err));
                this.value = '';
            };
        }

        const removeBtn = questionItem.querySelector('.remove-question-image-btn');
        if (removeBtn) {
            removeBtn.onclick = function () {
                const questionId = questionItem.dataset.questionId;
                removeQuestionImage(questionId, questionItem);
            };
        }

        const optionItems = questionItem.querySelectorAll('.option-item');
        optionItems.forEach(optionItem => {
            bindOptionEvents(optionItem, questionItem);
        });

        const addOptionBtn = questionItem.querySelector('.add-option-btn');
        if (addOptionBtn && !addOptionBtn.dataset.bound) {
            addOptionBtn.dataset.bound = 'true';
            addOptionBtn.onclick = function () {
                const questionId = questionItem.dataset.questionId;
                const optionsList = questionItem.querySelector('.options-list');
                if (!optionsList) return;
                const existingOptions = optionsList.querySelectorAll('.option-item');
                const nextNumber = existingOptions.length + 1;
                const optionText = `Вариант ${nextNumber}`;
                const questionType = questionItem.querySelector('.question-type').value;
                const tempId = getTempId();
                const inputType = questionType === 'single' ? 'radio' : 'checkbox';
                const nameAttr = questionType === 'single' ? `name="question_${questionId}"` : '';
                const newOptionHtml = `
                    <div class="option-item" data-option-id="${tempId}">
                        <input type="${inputType}" ${nameAttr} class="option-correct-${inputType}" data-option-id="${tempId}">
                        <span class="option-text-wrapper">
                            <input type="text" class="option-text" value="${escapeHtml(optionText)}" data-option-id="${tempId}" placeholder="Вариант ответа">
                        </span>
                        <button class="btn-icon delete-option-btn" title="Удалить">✕</button>
                    </div>`;
                const tempDiv = document.createElement('div');
                tempDiv.innerHTML = newOptionHtml;
                const newOption = tempDiv.firstElementChild;
                optionsList.appendChild(newOption);
                bindOptionEvents(newOption, questionItem);
                const input = newOption.querySelector('.option-text');
                if (input) {
                    input.focus();
                    input.select();
                }
                window._quizAddPendingAction({ type: 'createOption', tempId, questionId, text: optionText, isCorrect: false });
            };
        }

        const addTextOptionBtn = questionItem.querySelector('.add-text-option-btn');
        if (addTextOptionBtn && !addTextOptionBtn.dataset.bound) {
            addTextOptionBtn.dataset.bound = 'true';
            addTextOptionBtn.onclick = function () {
                const questionId = questionItem.dataset.questionId;
                const optionsList = questionItem.querySelector('.options-list');
                if (!optionsList) return;
                const emptyMsg = optionsList.querySelector('.empty-text-options');
                if (emptyMsg) emptyMsg.remove();
                const tempId = getTempId();
                const newOptionHtml = `
                    <div class="option-item text-option-item" data-option-id="${tempId}">
                        <input type="text" class="option-text text-answer-value" 
                               value="" data-option-id="${tempId}" 
                               placeholder="Правильный ответ (вариант)">
                        <button class="btn-icon delete-option-btn" title="Удалить">✕</button>
                    </div>`;
                const tempDiv = document.createElement('div');
                tempDiv.innerHTML = newOptionHtml;
                const newOption = tempDiv.firstElementChild;
                optionsList.appendChild(newOption);
                bindOptionEvents(newOption, questionItem);
                const input = newOption.querySelector('.option-text');
                if (input) input.focus();
                window._quizAddPendingAction({ type: 'createOption', tempId, questionId, text: '', isCorrect: true });
            };
        }
    }

    function bindOptionEvents(optionItem, questionItem) {
        const deleteBtn = optionItem.querySelector('.delete-option-btn');
        if (deleteBtn) {
            deleteBtn.onclick = function () {
                const optionId = optionItem.dataset.optionId;
                window._quizAddPendingAction({ type: 'deleteOption', optionId });
                optionItem.remove();
            };
        }

        const optionTextInput = optionItem.querySelector('.option-text');
        if (optionTextInput) {
            optionTextInput.addEventListener('blur', function () {
                const optionId = optionItem.dataset.optionId;
                const newValue = this.value;
                window._quizAddPendingAction({ type: 'updateOption', optionId, field: 'text', value: newValue });
            });
            optionTextInput.addEventListener('keypress', function (e) {
                if (e.key === 'Enter') this.blur();
            });
        }

        const correctInput = optionItem.querySelector('.option-correct-radio, .option-correct-checkbox');
        if (correctInput) {
            correctInput.addEventListener('change', function () {
                const optionId = optionItem.dataset.optionId;
                const isCorrect = this.checked;
                if (this.type === 'radio' && isCorrect) {
                    const name = this.name;
                    const container = questionItem.querySelector('.options-container');
                    if (container) {
                        container.querySelectorAll(`input[name="${CSSescape(name)}"]`).forEach(radio => {
                            if (radio !== this) {
                                const otherOptionId = radio.dataset.optionId;
                                window._quizAddPendingAction({ type: 'updateOption', optionId: otherOptionId, field: 'is_correct', value: false });
                            }
                        });
                    }
                }
                window._quizAddPendingAction({ type: 'updateOption', optionId, field: 'is_correct', value: isCorrect });
            });
        }
    }

    function updateOptionsList(questionItem, newType, lessonId, fetchFromServer = true) {
        // Этот метод больше не используется для смены типа, но оставлен для обратной совместимости.
    }

    function removeQuestionImage(questionId, questionItem) {
        fetch(`/api/quiz/question/${questionId}/remove_image/`, {
            method: 'POST',
            headers: { 'X-CSRFToken': getCsrfToken() }
        })
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                const wrapper = questionItem.querySelector('.question-image-wrapper');
                if (wrapper) wrapper.remove();
                hasImageChange = true;
            }
        })
        .catch(err => console.error(err));
    }

    const container = document.getElementById('questionsContainer');
    if (container) {
        container.querySelectorAll('.question-item').forEach(item => {
            bindQuestionEvents(item, lessonId);
            const qText = item.querySelector('.question-text');
            if (qText) {
                setTimeout(() => autoResizeTextareaElement(qText), 0);
            }
        });
    }

    // Инициализация Drag & Drop
    initGlobalDragAndDrop();
}

// === ГЛОБАЛЬНЫЙ DRAG & DROP ===
function initGlobalDragAndDrop() {
    const modal = document.getElementById('quizManageModal');
    if (!modal) return;

    if (modal.dataset.dragDropInitialized === 'true') return;
    modal.dataset.dragDropInitialized = 'true';

    let draggedItem = null;
    let currentHovered = null;

    modal.addEventListener('dragstart', function(e) {
        const item = e.target.closest('.question-item');
        if (!item) return;
        draggedItem = item;
        item.classList.add('dragging');
        e.dataTransfer.setData('text/plain', '');
        e.dataTransfer.effectAllowed = 'move';
    });

    modal.addEventListener('dragend', function(e) {
        if (draggedItem) {
            draggedItem.classList.remove('dragging');
            draggedItem = null;
        }
        if (currentHovered) {
            currentHovered.classList.remove('drag-over');
            currentHovered = null;
        }
        document.querySelectorAll('.question-item').forEach(el => el.classList.remove('drag-over'));
    });

    modal.addEventListener('dragover', function(e) {
        e.preventDefault();
        const item = e.target.closest('.question-item');
        if (!item || item === draggedItem) return;
        if (currentHovered && currentHovered !== item) {
            currentHovered.classList.remove('drag-over');
        }
        currentHovered = item;
        item.classList.add('drag-over');
    });

    modal.addEventListener('dragleave', function(e) {
        const item = e.target.closest('.question-item');
        if (currentHovered === item) {
            setTimeout(() => {
                if (currentHovered === item && !item.contains(document.querySelector(':hover'))) {
                    item.classList.remove('drag-over');
                    currentHovered = null;
                }
            }, 10);
        }
    });

    modal.addEventListener('drop', function(e) {
        e.preventDefault();
        const targetItem = e.target.closest('.question-item');
        if (!targetItem || targetItem === draggedItem) {
            if (currentHovered) currentHovered.classList.remove('drag-over');
            currentHovered = null;
            return;
        }
        if (currentHovered) currentHovered.classList.remove('drag-over');
        currentHovered = null;

        const container = document.getElementById('questionsContainer');
        if (!container) return;

        const rect = targetItem.getBoundingClientRect();
        const mouseY = e.clientY;
        const middle = rect.top + rect.height / 2;

        if (mouseY < middle) {
            container.insertBefore(draggedItem, targetItem);
        } else {
            container.insertBefore(draggedItem, targetItem.nextSibling);
        }

        if (window._quizSetOrderChange) {
            window._quizSetOrderChange(true);
        }
    });
}

function CSSescape(selector) {
    return selector.replace(/["\\]/g, '\\$&');
}

function escapeHtml(text) {
    return String(text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

document.addEventListener('focusin', function(e) {
    const select = e.target.closest('.select-wrapper select');
    if (select) {
        select.closest('.select-wrapper').classList.add('open');
    }
});

document.addEventListener('focusout', function(e) {
    const select = e.target.closest('.select-wrapper select');
    if (select) {
        setTimeout(() => {
            const wrapper = select.closest('.select-wrapper');
            if (wrapper && !wrapper.contains(document.activeElement)) {
                wrapper.classList.remove('open');
            }
        }, 100);
    }
});

document.addEventListener('mousedown', function(e) {
    const select = e.target.closest('.select-wrapper select');
    if (select) {
        if (document.activeElement === select) {
            setTimeout(() => select.blur(), 0);
        }
    }
});