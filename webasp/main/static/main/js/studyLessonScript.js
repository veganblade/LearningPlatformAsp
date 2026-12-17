// studyLessonScript.js

// ========== Завершение урока ==========
function completeLesson() {
    const btn = document.getElementById('complete-btn');
    const progressBar = document.getElementById('progress-bar');

    if (btn.textContent.includes('Урок изучен')) {
        alert('Этот урок уже изучен!');
        return;
    }

    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Сохранение...';

    fetch(`/lesson/${lessonId}/complete/`, {
        method: 'POST',
        headers: {
            'X-CSRFToken': getCsrfToken(),
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: `csrfmiddlewaretoken=${getCsrfToken()}`
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            progressBar.style.width = '100%';
            progressBar.classList.add('progress-animation');
            btn.innerHTML = '✓ Урок изучен';
            btn.style.background = '#28a745';
            setTimeout(() => {
                if (data.next_lesson_url) {
                    if (confirm('Урок изучен! Перейти к следующему уроку?')) {
                        window.location.href = data.next_lesson_url;
                    }
                } else {
                    alert('Поздравляем! Вы завершили этот курс!');
                }
            }, 1000);
        } else {
            btn.disabled = false;
            btn.innerHTML = 'Отметить как изученный';
            alert(data.error || 'Ошибка при сохранении прогресса');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        btn.disabled = false;
        btn.innerHTML = 'Отметить как изученный';
        alert('Ошибка сети');
    });
}

function getCsrfToken() {
    const token = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
    if (token) return token;
    const cookies = document.cookie.split(';');
    for (let cookie of cookies) {
        const [name, value] = cookie.trim().split('=');
        if (name === 'csrftoken') return value;
    }
    return null;
}

// Спиннер
const style = document.createElement('style');
style.textContent = `
    .spinner {
        display: inline-block;
        width: 12px;
        height: 12px;
        border: 2px solid rgba(255,255,255,0.3);
        border-radius: 50%;
        border-top-color: white;
        animation: spin 1s ease-in-out infinite;
        margin-right: 8px;
    }
    @keyframes spin {
        to { transform: rotate(360deg); }
    }
    .progress-animation {
        transition: width 1s ease-in-out;
    }
`;
document.head.appendChild(style);

// Авто-завершение через 30 секунд просмотра видео
let watchTimer;
const video = document.querySelector('video, iframe');
if (video) {
    video.addEventListener('play', function() {
        watchTimer = setTimeout(() => {
            const btn = document.getElementById('complete-btn');
            if (btn && !btn.textContent.includes('Урок изучен')) {
                completeLesson();
            }
        }, 30000);
    });
    video.addEventListener('pause', function() {
        clearTimeout(watchTimer);
    });
}

const pathParts = window.location.pathname.split('/');
const lessonId = pathParts[pathParts.indexOf('lesson') + 1];

// ========== Тестирование ==========
const quizModal = document.getElementById('quizModal');
const quizContainer = document.getElementById('quizContainer');
const quizResultContainer = document.getElementById('quizResultContainer');
const confirmActionModal = document.getElementById('confirmActionModal');
const confirmActionTitle = document.getElementById('confirmActionTitle');
const confirmActionMessage = document.getElementById('confirmActionMessage');
const confirmActionBtn = document.getElementById('confirmActionBtn');
let pendingConfirmCallback = null;

async function openQuizModal() {
    quizModal.classList.add('show');
    document.body.classList.add('no-scroll');

    const content = quizModal.querySelector('.modal-content');
    if (content) {
        content.style.maxWidth = '1100px';
        content.style.width = '1100px';
        content.style.maxHeight = '95vh';
        content.style.height = '95vh';
    }

    quizContainer.innerHTML = '<p>Загрузка вопросов...</p>';
    quizResultContainer.style.display = 'none';

    try {
        const res = await fetch(`/api/quiz/questions/${lessonId}/`);
        const data = await res.json();
        if (data.questions) {
            const lessonTitle = document.querySelector('.lesson-heading')?.textContent || 'Тест';
            renderQuestions(data.questions, lessonTitle);
        } else {
            quizContainer.innerHTML = '<p>Вопросы не найдены.</p>';
        }
    } catch (err) {
        quizContainer.innerHTML = '<p>Ошибка загрузки вопросов.</p>';
    }
}

// Обычное закрытие теста – показывает предупреждение
function closeQuizModal() {
    showConfirmModal(
        'Предупреждение',
        'Ваши ответы не будут сохранены. Выйти?',
        forceCloseQuiz
    );
}

// Принудительное закрытие без сохранения
function forceCloseQuiz() {
    quizModal.classList.remove('show');
    document.body.classList.remove('no-scroll');
}

// Подтверждение завершения теста
function confirmSubmitQuiz() {
    showConfirmModal(
        'Завершить тест',
        'Отправить ответы на проверку?',
        submitQuiz
    );
}

function renderQuestions(questions, lessonTitle = 'Тест') {
    let html = `
        <div class="modal-header">
            <h3>Тестирование: ${lessonTitle}</h3>
            <span class="modal-close" onclick="closeQuizModal()">×</span>
        </div>
    `;

    questions.forEach((q, index) => {
        html += `<div class="question-item" data-question-id="${q.id}">`;
        
        // 1. Заголовок вопроса (номер + текст)
        html += `<div class="question-header">`;
        html += `<span class="question-order">${index + 1}.</span>`;
        html += `<div class="question-text">${escapeHtml(q.text)}</div>`;
        html += `</div>`;

        // 2. Изображение (если есть) – теперь между текстом и вариантами
        if (q.image_url) {
            html += `<div class="question-image"><img src="${q.image_url}" alt="Изображение вопроса" class="question-img"></div>`;
        }

        // 3. Варианты ответов
        if (q.type === 'single' || q.type === 'multiple') {
            html += `<div class="options-container">`;
            html += `<div class="options-stripe"></div>`;
            html += `<div class="options-list-wrapper">`;
            html += `<div class="options-list">`;
            q.options.forEach(opt => {
                const inputType = q.type === 'single' ? 'radio' : 'checkbox';
                const nameAttr = q.type === 'single' ? `name="question_${q.id}"` : '';
                html += `<div class="option-item" data-option-id="${opt.id}">`;
                html += `<input type="${inputType}" ${nameAttr} class="option-correct-${inputType}" value="${opt.id}" data-option-id="${opt.id}" id="opt_${opt.id}">`;
                html += `<span class="option-text-wrapper">`;
                html += `<label class="option-text" for="opt_${opt.id}">${escapeHtml(opt.text)}</label>`;
                html += `</span>`;
                html += `</div>`;
            });
            html += `</div>`;
            html += `</div>`;
            html += `</div>`;
        } else if (q.type === 'text') {
            html += `<div class="options-container">`;
            html += `<div class="options-stripe"></div>`;
            html += `<div class="options-list-wrapper">`;
            html += `<textarea class="text-answer-field" name="question_${q.id}" rows="1" placeholder="Ваш ответ"></textarea>`;
            html += `</div>`;
            html += `</div>`;
        }

        html += `</div>`;
    });

    html += `<button id="submitQuizBtn" class="btn btn-primary" style="margin-top:20px;width:100%;">Завершить тест</button>`;
    quizContainer.innerHTML = html;

    // Автоматическое расширение текстовых полей
    document.querySelectorAll('.text-answer-field').forEach(textarea => {
        const adjustHeight = () => {
            textarea.style.height = 'auto';
            textarea.style.height = (textarea.scrollHeight) + 'px';
        };
        textarea.addEventListener('input', adjustHeight);
        adjustHeight();
    });

    document.getElementById('submitQuizBtn').addEventListener('click', confirmSubmitQuiz);
}

function escapeHtml(text) {
    return String(text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

async function submitQuiz() {
    const answers = {};
    document.querySelectorAll('.question-item').forEach(questionDiv => {
        const questionId = questionDiv.dataset.questionId;
        const inputs = questionDiv.querySelectorAll('input:checked, textarea');
        if (inputs.length > 0) {
            if (inputs[0].type === 'textarea') {
                answers[questionId] = inputs[0].value;
            } else {
                answers[questionId] = Array.from(inputs).map(i => i.value);
            }
        }
    });

    try {
        const res = await fetch(`/api/quiz/submit/${lessonId}/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ answers })
        });
        const data = await res.json();
        if (data.success) {
            // Закрываем модальное окно и показываем результат на странице
            forceCloseQuiz();
            showResultOnPage(data);
        } else {
            alert('Ошибка при проверке теста');
        }
    } catch (err) {
        alert('Ошибка сети');
    }
}

// Отображает результат теста в блоке "Тестирование" на основной странице
function showResultOnPage(data) {
    const quizPanel = document.querySelector('.lesson-text-panel:has(#startQuizBtn), .lesson-text-panel:has(#retakeQuizBtn)');
    if (!quizPanel) return;

    // Обновляем содержимое панели
    quizPanel.innerHTML = `
        <h4 class="lesson-panel-title">Тестирование</h4>
        <div class="quiz-result">
            <div class="score">${data.percent}%</div>
            <div class="grade">Оценка: ${data.grade || 'не определена'}</div>
            <p>Правильных ответов: ${data.score} из ${data.total}</p>
            <button id="retakeQuizBtnPage" class="btn btn-primary">Пройти заново</button>
        </div>
    `;

    // Привязываем кнопку повторного прохождения
    const retakeBtn = document.getElementById('retakeQuizBtnPage');
    if (retakeBtn) {
        retakeBtn.addEventListener('click', openQuizModal);
    }
}

// ========== Модальное окно подтверждения ==========
function showConfirmModal(title, message, onConfirm) {
    confirmActionTitle.textContent = title;
    confirmActionMessage.textContent = message;
    pendingConfirmCallback = onConfirm;
    confirmActionModal.classList.add('show');
    document.body.classList.add('no-scroll');
}

function closeConfirmAction() {
    confirmActionModal.classList.remove('show');
    document.body.classList.remove('no-scroll');
    pendingConfirmCallback = null;
}

confirmActionBtn.addEventListener('click', function() {
    if (pendingConfirmCallback) {
        pendingConfirmCallback();
    }
    closeConfirmAction();
});

// Закрытие по клику вне модального окна подтверждения
window.addEventListener('click', function(e) {
    if (e.target === confirmActionModal) {
        closeConfirmAction();
    }
});

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', function() {
    const startBtn = document.getElementById('startQuizBtn');
    const retakeBtn = document.getElementById('retakeQuizBtn');
    if (startBtn) startBtn.addEventListener('click', openQuizModal);
    if (retakeBtn) retakeBtn.addEventListener('click', openQuizModal);

    if (window.quizData && window.quizData.hasAttempt) {
        const btn = document.getElementById('retakeQuizBtnMain');
        if (btn) btn.style.display = 'block';
    }
});

// === Отображение детальных результатов ===
// === Отображение детальных результатов ===
function openResultModal(data) {
    const modal = document.getElementById('quizResultModal');
    const body = document.getElementById('quizResultBody');
    if (!modal || !body) return;

    let html = `
        <div class="result-summary">
            <div class="result-score">${data.percent}%</div>
            <div class="result-grade">Оценка: ${data.grade || 'не определена'}</div>
            <p>Правильных ответов: ${data.score} из ${data.total}</p>
        </div>
        <div class="result-details">
            <h4>Детали по вопросам</h4>
    `;

    data.results.forEach((r, index) => {
        const statusClass = r.is_correct ? 'correct' : 'incorrect';
        const statusIcon = r.is_correct ? '✅' : '❌';
        const studentAnswers = r.student_answers_text.join(', ');
        const correctAnswers = r.correct_answers_text.join(', ');
        html += `
            <div class="result-question ${statusClass}">
                <div class="result-question-header">
                    <span class="result-question-number">${index + 1}.</span>
                    <span class="result-question-text">${escapeHtml(r.question_text)}</span>
                    <span class="result-status-icon">${statusIcon}</span>
                </div>
                <div class="result-answer-row">
                    <span class="result-label">Ваш ответ:</span>
                    <span class="result-student-answer">${escapeHtml(studentAnswers)}</span>
                </div>
                <div class="result-answer-row">
                    <span class="result-label">Правильный ответ:</span>
                    <span class="result-correct-answer">${escapeHtml(correctAnswers)}</span>
                </div>
            </div>
        `;
    });

    html += `</div>`;
    body.innerHTML = html;
    modal.classList.add('show');
    document.body.classList.add('no-scroll');
}

// Обновлённая функция submitQuiz
async function submitQuiz() {
    const answers = {};
    document.querySelectorAll('.question-item').forEach(questionDiv => {
        const questionId = questionDiv.dataset.questionId;
        const inputs = questionDiv.querySelectorAll('input:checked, textarea');
        if (inputs.length > 0) {
            if (inputs[0].type === 'textarea') {
                answers[questionId] = inputs[0].value;
            } else {
                answers[questionId] = Array.from(inputs).map(i => i.value);
            }
        }
    });

    try {
        const res = await fetch(`/api/quiz/submit/${lessonId}/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ answers })
        });
        const data = await res.json();
        if (data.success) {
            forceCloseQuiz();
            openResultModal(data);
        } else {
            alert('Ошибка при проверке теста');
        }
    } catch (err) {
        alert('Ошибка сети');
    }
}

function closeResultModal() {
    const modal = document.getElementById('quizResultModal');
    if (modal) {
        modal.classList.remove('show');
        document.body.classList.remove('no-scroll');
    }
}

// Обновляем инициализацию обработчиков при загрузке страницы
document.addEventListener('DOMContentLoaded', function() {
    // Существующие обработчики для кнопок startQuiz и retakeQuiz
    const startBtn = document.getElementById('startQuizBtn');
    const retakeBtn = document.getElementById('retakeQuizBtn');
    if (startBtn) startBtn.addEventListener('click', openQuizModal);
    if (retakeBtn) retakeBtn.addEventListener('click', openQuizModal);

    // Обработчик для кнопки "Пройти заново" из модалки результатов
    const retakeFromResultBtn = document.getElementById('retakeQuizFromResultBtn');
    if (retakeFromResultBtn) {
        retakeFromResultBtn.addEventListener('click', function() {
            closeResultModal();
            openQuizModal();
        });
    }
});