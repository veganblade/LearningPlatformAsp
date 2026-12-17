// studyCourseScript.js

let courseId = window.location.pathname.split('/')[3];
let courseCompleted = false;
let lastStats = null;

document.addEventListener('DOMContentLoaded', function() {
    console.log('Course ID:', courseId);

    // Клик по уроку
    document.querySelectorAll('.lesson-item').forEach(item => {
        item.addEventListener('click', function(e) {
            if (!e.target.closest('a')) {
                const lessonId = this.getAttribute('data-lesson-id');
                const lessonType = this.getAttribute('data-lesson-type');
                if (lessonId) {
                    trackLessonView(lessonId);
                    openLesson(lessonId, lessonType);
                }
            }
        });
    });

    // Проверка статуса
    checkCourseStatus();

    // Обработчик кнопки "Завершить обучение"
    document.addEventListener('click', function(e) {
        const btn = e.target.closest('#completeCourseBtn');
        if (btn && !btn.disabled && btn.classList.contains('completed')) {
            handleCourseCompletion();
        }
    });
});

// ===== ПРОВЕРКА СТАТУСА =====
function checkCourseStatus() {
    if (document.querySelector('.course-completed-badge')) {
        courseCompleted = true;
        return;
    }
    checkLocalCompletion();
    fetch(`/api/course/${courseId}/status/`, {
        method: 'GET',
        headers: { 'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json' }
    })
    .then(r => r.json())
    .then(data => {
        if (data.success && data.completed) {
            courseCompleted = true;
            replaceButtonWithBadge();
        }
    })
    .catch(e => console.error(e));
}

function checkLocalCompletion() {
    const completed = document.querySelectorAll('.lesson-item.completed').length;
    const total = document.querySelectorAll('.lesson-item').length;
    const btn = document.getElementById('completeCourseBtn');
    if (btn && completed === total && total > 0 && !courseCompleted) {
        btn.classList.add('completed');
        btn.textContent = 'Завершить обучение';
        btn.disabled = false;
    } else if (btn) {
        btn.classList.remove('completed');
        btn.textContent = 'Продолжить обучение';
        btn.disabled = false;
    }
}

// ===== ОБРАБОТЧИК ЗАВЕРШЕНИЯ =====
function handleCourseCompletion() {
    const btn = document.getElementById('completeCourseBtn');
    if (courseCompleted || !btn || btn.disabled) return;
    if (!btn.classList.contains('completed')) {
        continueLearning();
        return;
    }

    btn.disabled = true;
    btn.textContent = 'Завершение...';

    const stats = collectCourseStatistics();
    submitCourseCompletion(stats, btn);
}

function collectCourseStatistics() {
    const dateEl = document.querySelector('.date-value');
    let enrollDate = new Date();
    if (dateEl) {
        const parts = dateEl.textContent.trim().split('.');
        if (parts.length === 3) enrollDate = new Date(parts[2], parts[1]-1, parts[0]);
    }
    const days = Math.ceil((new Date() - enrollDate) / (1000*60*60*24)) || 1;
    const videos = document.querySelectorAll('.lesson-item.completed[data-lesson-type="video"]').length;
    const materials = document.querySelectorAll('.material-item').length;
    const total = document.querySelectorAll('.lesson-item').length;
    return {
        days_spent: days,
        videos_watched: videos,
        materials_downloaded: materials,
        total_lessons: total,
        statistics: JSON.stringify({})
    };
}

function submitCourseCompletion(stats, btn) {
    fetch(`/api/course/${courseId}/complete/`, {
        method: 'POST',
        headers: {
            'X-CSRFToken': getCookie('csrftoken'),
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(stats)
    })
    .then(r => r.json())
    .then(data => {
        console.log('Completion success:', data);
        courseCompleted = true;
        lastStats = stats;
        replaceButtonWithBadge();
        showCompletionModal(stats);
    })
    .catch(err => {
        console.error(err);
        btn.disabled = false;
        btn.textContent = 'Завершить обучение';
        courseCompleted = true;
        lastStats = stats;
        replaceButtonWithBadge();
        showCompletionModal(stats);
    });
}

function replaceButtonWithBadge() {
    const btn = document.getElementById('completeCourseBtn');
    if (!btn) return;
    if (document.querySelector('.course-completed-badge')) {
        btn.remove();
        return;
    }
    const badge = document.createElement('div');
    badge.className = 'course-completed-badge';
    badge.textContent = '✅ Курс успешно пройден';
    badge.style.cursor = 'pointer';
    badge.addEventListener('click', function(e) {
        e.stopPropagation();
        openStatsModal();
    });
    btn.replaceWith(badge);
    courseCompleted = true;
}

// ===== НАВИГАЦИЯ =====
function openLesson(id, type) {
    id = parseInt(id);
    if (isNaN(id)) return;
    window.location.href = type === 'quiz' ? `/lesson/${id}/quiz/` : `/lesson/${id}/`;
}
function continueLearning() {
    const first = document.querySelector('.lesson-item:not(.completed)');
    if (first) first.click();
    else { const any = document.querySelector('.lesson-item'); if (any) any.click(); }
}

// ===== ТРЕКИНГ =====
function trackLessonView(id) {
    fetch('/api/track/lesson/', {
        method: 'POST',
        headers: { 'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json' },
        body: JSON.stringify({ lesson_id: id, watch_duration: 0, is_completed: false })
    }).catch(e => console.error(e));
}
function trackMaterialDownload(id) {
    fetch('/api/track/material/', {
        method: 'POST',
        headers: { 'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json' },
        body: JSON.stringify({ material_id: id, course_id: courseId })
    }).catch(e => console.error(e));
}

// ===== МОДАЛЬНОЕ ОКНО =====
function showCompletionModal(stats, noConfetti = false) {
    const modal = document.getElementById('completionModal');
    if (!modal) return;

    document.getElementById('daysSpent').textContent = stats.days_spent || 1;
    document.getElementById('videosWatched').textContent = stats.videos_watched + ' / ' + stats.total_lessons;
    document.getElementById('materialsDownloaded').textContent = stats.materials_downloaded;
    document.getElementById('completionDate').textContent = new Date().toLocaleDateString('ru-RU');

    modal.classList.add('show');

    if (!noConfetti && typeof confetti !== 'undefined') {
        // Медленная анимация
        confetti({
            particleCount: 150,
            spread: 100,
            startVelocity: 30,
            decay: 0.99,
            gravity: 0.08,
            ticks: 600,
            origin: { y: 0.6 }
        });
        setTimeout(() => {
            confetti({
                particleCount: 100,
                spread: 80,
                startVelocity: 25,
                decay: 0.99,
                gravity: 0.06,
                ticks: 600,
                origin: { y: 0.5, x: 0.3 }
            });
            confetti({
                particleCount: 100,
                spread: 80,
                startVelocity: 25,
                decay: 0.99,
                gravity: 0.06,
                ticks: 600,
                origin: { y: 0.5, x: 0.7 }
            });
        }, 1000);
        setTimeout(() => {
            confetti({
                particleCount: 80,
                spread: 60,
                startVelocity: 20,
                decay: 1.0,
                gravity: 0.02,
                ticks: 800,
                origin: { y: 0.4, x: 0.5 }
            });
        }, 2000);
        setTimeout(() => {
            confetti({
                particleCount: 60,
                spread: 50,
                startVelocity: 15,
                decay: 1.0,
                gravity: 0.01,
                ticks: 800,
                origin: { y: 0.3, x: 0.2 }
            });
            confetti({
                particleCount: 60,
                spread: 50,
                startVelocity: 15,
                decay: 1.0,
                gravity: 0.01,
                ticks: 800,
                origin: { y: 0.3, x: 0.8 }
            });
        }, 3000);
    }
}

function openStatsModal() {
    if (lastStats) {
        showCompletionModal(lastStats, true); // без конфетти
    } else {
        const stats = collectCourseStatistics();
        lastStats = stats;
        showCompletionModal(stats, true);
    }
}

function closeModal() {
    document.getElementById('completionModal')?.classList.remove('show');
}

function goToMyCourses() {
    window.location.href = '/my-courses/';
}

// ===== ОБРАБОТЧИК СКАЧИВАНИЯ =====
document.addEventListener('click', function(e) {
    const btn = e.target.closest('.material-download-btn');
    if (btn) {
        const item = btn.closest('.material-item');
        if (item) {
            const id = item.getAttribute('data-material-id');
            if (id) trackMaterialDownload(id);
        }
    }
});

// ===== CSRF =====
function getCookie(name) {
    let v = null;
    if (document.cookie) {
        document.cookie.split(';').forEach(c => {
            const [k, val] = c.trim().split('=');
            if (k === name) v = decodeURIComponent(val);
        });
    }
    return v;
}