// coursesScript.js
// Поиск, фильтр по уровню и запись на курсы

let searchTimeout = null;
let allCourses = [];
let currentCourseId = null;
let currentCourseElement = null;
let selectedLevelFilter = 'all';

document.addEventListener('DOMContentLoaded', function () {
    console.log('Страница курсов загружена');

    collectCoursesData();
    initializeSearch();
    initializeLevelFilters();
    initializeEnrollment();
});

// ======================================================
// СБОР ДАННЫХ КУРСОВ
// ======================================================
function collectCoursesData() {
    const courseCards = document.querySelectorAll('.course-card');
    allCourses = [];

    courseCards.forEach(card => {
        allCourses.push({
            id: card.dataset.courseId,
            title: card.dataset.courseTitle || '',
            description: card.dataset.courseDescription || '',
            teacher: card.dataset.courseTeacher || '',
            level: card.dataset.courseLevel || '',
            levelKey: (card.dataset.courseLevelKey || '').trim().toLowerCase(),
            category: card.dataset.courseCategory || '',
            element: card
        });
    });

    console.log('Собрано курсов:', allCourses.length);
}

// ======================================================
// ФИЛЬТР ПО УРОВНЮ
// ======================================================
function initializeLevelFilters() {
    const levelButtons = document.querySelectorAll('.filter-chip[data-filter-group="level"]');

    if (!levelButtons.length) {
        console.warn('Кнопки фильтра по уровню не найдены');
        return;
    }

    levelButtons.forEach(button => {
        button.addEventListener('click', function () {
            const value = this.dataset.filterValue || 'all';
            selectedLevelFilter = value;
            updateLevelButtons();
            applyLevelFilter();
        });
    });

    updateLevelButtons();
    applyLevelFilter();
}

function updateLevelButtons() {
    const levelButtons = document.querySelectorAll('.filter-chip[data-filter-group="level"]');
    levelButtons.forEach(button => {
        const value = button.dataset.filterValue || 'all';
        button.classList.toggle('is-active', value === selectedLevelFilter);
    });
}

function applyLevelFilter() {
    const courseCards = document.querySelectorAll('.course-card');
    const coursesCount = document.getElementById('courses-count');
    let visibleCount = 0;

    courseCards.forEach(card => {
        const levelKey = (card.dataset.courseLevelKey || '').trim().toLowerCase();
        const shouldShow = selectedLevelFilter === 'all' || levelKey === selectedLevelFilter;
        card.style.display = shouldShow ? '' : 'none';
        if (shouldShow) visibleCount++;
    });

    if (coursesCount) coursesCount.textContent = visibleCount;
    removeAllHighlights();
}

// ======================================================
// ПОИСК
// ======================================================
function initializeSearch() {
    const searchInput = document.getElementById('course-search');
    const searchButton = document.getElementById('search-button');
    const searchResults = document.getElementById('search-results');

    if (!searchInput) {
        console.error('Поле поиска не найдено!');
        return;
    }

    searchInput.addEventListener('input', function (e) {
        clearTimeout(searchTimeout);
        const query = e.target.value.trim();
        if (query.length === 0) {
            hideSearchResults();
            removeAllHighlights();
            return;
        }
        searchTimeout = setTimeout(() => performSearch(query), 300);
    });

    if (searchButton) {
        searchButton.addEventListener('click', function () {
            const query = searchInput.value.trim();
            if (query) performSearch(query);
        });
    }

    document.addEventListener('click', function (e) {
        const clickedInsideResults = searchResults && searchResults.contains(e.target);
        const clickedInsideInput = searchInput.contains(e.target);
        const clickedInsideButton = searchButton ? searchButton.contains(e.target) : false;
        if (!clickedInsideResults && !clickedInsideInput && !clickedInsideButton) {
            hideSearchResults();
        }
    });

    searchInput.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
            hideSearchResults();
            this.value = '';
            removeAllHighlights();
        }
        if (e.key === 'Enter') {
            const query = this.value.trim();
            if (query) performSearch(query);
        }
    });
}

function performSearch(query) {
    if (!query || query.length < 1) {
        hideSearchResults();
        removeAllHighlights();
        return;
    }

    const results = searchCourses(query.toLowerCase());
    if (results.length > 0) {
        displaySearchResults(results, query);
        highlightFoundCourses(results);
    } else {
        displayNoResults(query);
        removeAllHighlights();
    }
}

function searchCourses(query) {
    return allCourses.filter(course => {
        const searchString = `
            ${course.title || ''}
            ${course.description || ''}
            ${course.teacher || ''}
            ${course.level || ''}
            ${course.category || ''}
        `.toLowerCase();
        return searchString.includes(query);
    });
}

function displaySearchResults(results, query) {
    const searchResults = document.getElementById('search-results');
    if (!searchResults) return;

    let html = `
        <div class="search-results-header">
            <h3 class="search-results-title">
                Найдено курсов: <span class="search-results-count">${results.length}</span>
            </h3>
        </div>
    `;

    results.forEach((course) => {
        const highlightedTitle = highlightText(course.title, query);
        html += `
            <div class="search-result-item" data-course-id="${course.id}">
                <div style="display: flex; align-items: center; gap: 12px;">
                    <div style="font-size: 1.2rem; opacity: 0.7;">📚</div>
                    <div style="flex: 1;">
                        <h4 class="search-result-name">${highlightedTitle}</h4>
                        <p class="search-result-path">
                            Преподаватель: ${course.teacher} | Категория: ${course.category}
                        </p>
                    </div>
                </div>
            </div>
        `;
    });

    searchResults.innerHTML = html;
    searchResults.style.display = 'block';

    document.querySelectorAll('.search-result-item').forEach(item => {
        item.addEventListener('click', function () {
            navigateToCourse(this.dataset.courseId);
        });
    });
}

function highlightFoundCourses(results) {
    removeAllHighlights();
    results.forEach(course => {
        if (course.element) {
            course.element.style.boxShadow = '0 0 0 3px rgba(102, 126, 234, 0.5)';
            course.element.style.border = '2px solid #667eea';
            course.element.style.transition = 'all 0.3s';
        }
    });
}

function removeAllHighlights() {
    document.querySelectorAll('.course-card').forEach(card => {
        card.style.boxShadow = '';
        card.style.border = '';
        card.style.transition = '';
    });
}

function displayNoResults(query) {
    const searchResults = document.getElementById('search-results');
    if (!searchResults) return;
    searchResults.innerHTML = `
        <div class="search-no-results">
            <div class="search-no-results-icon">🔍</div>
            <p class="search-no-results-text">Ничего не найдено по запросу: "${query}"</p>
        </div>
    `;
    searchResults.style.display = 'block';
}

function highlightText(text, query) {
    if (!text || !query) return text;
    const regex = new RegExp(`(${query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
    return text.replace(regex, '<span class="search-highlight">$1</span>');
}

function navigateToCourse(courseId) {
    const courseElement = document.querySelector(`.course-card[data-course-id="${courseId}"]`);
    if (courseElement) {
        const isHidden = window.getComputedStyle(courseElement).display === 'none';
        if (isHidden) {
            selectedLevelFilter = 'all';
            updateLevelButtons();
            applyLevelFilter();
        }
        courseElement.scrollIntoView({ behavior: 'smooth', block: 'center' });
        courseElement.style.boxShadow = '0 0 0 4px rgba(102, 126, 234, 0.8)';
        courseElement.style.border = '3px solid #667eea';
        let blinkCount = 0;
        const blinkInterval = setInterval(() => {
            if (blinkCount % 2 === 0) {
                courseElement.style.boxShadow = '0 0 0 4px rgba(102, 126, 234, 0.8)';
            } else {
                courseElement.style.boxShadow = '0 0 0 2px rgba(102, 126, 234, 0.5)';
            }
            blinkCount++;
            if (blinkCount >= 6) {
                clearInterval(blinkInterval);
                courseElement.style.boxShadow = '';
                courseElement.style.border = '';
            }
        }, 300);
    }
    hideSearchResults();
    const searchInput = document.getElementById('course-search');
    if (searchInput) searchInput.value = '';
    removeAllHighlights();
}

function hideSearchResults() {
    const searchResults = document.getElementById('search-results');
    if (searchResults) searchResults.style.display = 'none';
}

// ======================================================
// ЗАПИСЬ НА КУРСЫ (исправленная версия)
// ======================================================
function initializeEnrollment() {
    document.querySelectorAll('.enroll-button').forEach(button => {
        button.addEventListener('click', function (e) {
            e.preventDefault();
            e.stopPropagation();
            const courseId = this.getAttribute('data-course-id');
            if (courseId) showEnrollModal(courseId, this);
        });
    });

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') closeEnrollModal();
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

function showEnrollModal(courseId, element) {
    const courseCard = element.closest('.course-card');
    if (!courseCard) {
        console.error('Карточка курса не найдена');
        return;
    }

    document.getElementById('enroll-course-title').textContent = courseCard.dataset.courseTitle || 'Название курса';
    document.getElementById('enroll-course-description').textContent = courseCard.dataset.courseDescription || 'Описание курса';
    document.getElementById('enroll-course-teacher').textContent = courseCard.dataset.courseTeacher || 'Не указан';
    document.getElementById('enroll-course-level').textContent = courseCard.dataset.courseLevel || 'Начальный';
    document.getElementById('enroll-course-category').textContent = courseCard.dataset.courseCategory || 'Общее';

    currentCourseId = courseId;
    currentCourseElement = element;

    // Показываем кнопки, скрываем успех
    document.getElementById('enrollConfirmBtn').style.display = 'inline-flex';
    document.querySelector('#enroll-modal .modal-actions .btn-secondary').style.display = 'inline-flex';
    document.getElementById('enrollSuccessCloseBtn').style.display = 'none';
    document.getElementById('enroll-success').style.display = 'none';

    const modal = document.getElementById('enroll-modal');
    modal.classList.add('show');
    document.body.classList.add('no-scroll');
}

function closeEnrollModal() {
    const modal = document.getElementById('enroll-modal');
    modal.classList.remove('show');
    document.body.classList.remove('no-scroll');
    currentCourseId = null;
    currentCourseElement = null;
}

function confirmEnrollment() {
    if (!currentCourseId || !currentCourseElement) return;

    const csrfToken = getCsrfToken();
    if (!csrfToken) {
        alert('Ошибка безопасности. Перезагрузите страницу.');
        return;
    }

    const button = currentCourseElement;
    button.disabled = true;
    button.innerHTML = '<span>Запись...</span>';
    button.style.opacity = '0.7';

    fetch(`/course/enroll/${currentCourseId}/`, {
        method: 'POST',
        headers: {
            'X-CSRFToken': csrfToken,
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: `csrfmiddlewaretoken=${csrfToken}`
    })
    .then(response => {
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        return response.json();
    })
    .then(data => {
        if (data.success) {
            // Скрываем кнопки, показываем успех
            document.getElementById('enrollConfirmBtn').style.display = 'none';
            document.querySelector('#enroll-modal .modal-actions .btn-secondary').style.display = 'none';
            document.getElementById('enrollSuccessCloseBtn').style.display = 'inline-flex';

            const successBlock = document.getElementById('enroll-success');
            successBlock.style.display = 'block';

            // Обновляем кнопку на карточке
            button.disabled = false;
            button.innerHTML = 'Открыть';
            button.style.background = '#2f2fa2';
            button.style.opacity = '1';
            button.onclick = function(e) {
                e.preventDefault();
                window.location.href = `/course/study/${currentCourseId}/`;
            };

            // ⛔ Убрал автоматическое закрытие
        } else {
            button.disabled = false;
            button.innerHTML = 'Записаться';
            button.style.opacity = '1';
            alert(data.error || 'Ошибка при записи на курс');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        button.disabled = false;
        button.innerHTML = 'Записаться';
        button.style.opacity = '1';
        alert('Ошибка сети или сервера. Попробуйте еще раз.');
    });
}

// Экспорт функций для глобального доступа
window.showEnrollModal = showEnrollModal;
window.closeEnrollModal = closeEnrollModal;
window.confirmEnrollment = confirmEnrollment;