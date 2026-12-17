// teacherPanelScript.js

let knowledgeToDeleteId = null;
let knowledgeToDeleteTitle = '';

function openCourseStructure(courseId) {
    window.location.href = `/teacher/course/${courseId}/`;
}

function switchTab(tabName, button) {
    document.querySelectorAll('.tab-content').forEach(tab => tab.classList.remove('active'));
    document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
    document.getElementById(tabName + '-tab').classList.add('active');
    button.classList.add('active');
    localStorage.setItem('teacherTab', tabName);
}

document.addEventListener('DOMContentLoaded', function() {
    const filterMine = document.getElementById('filter-mine');
    const filterAll = document.getElementById('filter-all');
    const container = document.getElementById('knowledge-items-container');
    const filterChips = document.querySelectorAll('.filter-chip');
    const activeClass = 'filter-chip--active';
    const searchInput = document.querySelector('.search-input');

    let currentFilter = 'mine';
    let currentSearch = '';
    let pendingRequest = null;

    if (!filterMine || !filterAll || !container) return;

    function setActiveFilter(activeButton) {
        filterChips.forEach(btn => btn.classList.remove(activeClass));
        activeButton.classList.add(activeClass);
        currentFilter = activeButton.dataset.filter;
        const url = new URL(window.location);
        url.searchParams.set('filter', currentFilter);
        if (currentSearch) url.searchParams.set('search', currentSearch);
        else url.searchParams.delete('search');
        window.history.pushState({}, '', url);
    }

    function loadMaterials(filter, search) {
        if (pendingRequest) {
            pendingRequest.abort();
            pendingRequest = null;
        }

        const params = new URLSearchParams();
        params.set('filter', filter);
        if (search) params.set('search', search);
        params.set('ajax', '1');

        // Показываем индикатор загрузки внутри контейнера (не заменяя сам контейнер)
        container.innerHTML = `
            <div class="knowledge-loading">
                <div class="spinner"></div>
                <span>Загрузка...</span>
            </div>
        `;

        const controller = new AbortController();
        pendingRequest = controller;

        fetch(`/teacher-panel/?${params.toString()}`, {
            headers: { 'X-Requested-With': 'XMLHttpRequest' },
            signal: controller.signal
        })
        .then(response => {
            if (!response.ok) throw new Error('Ошибка загрузки');
            return response.text();
        })
        .then(html => {
            pendingRequest = null;
            // Создаём временный контейнер для парсинга HTML
            const temp = document.createElement('div');
            temp.innerHTML = html;
            
            // Очищаем текущий контейнер (но сам контейнер остаётся)
            container.innerHTML = '';
            
            // Перемещаем все дочерние элементы из temp в container
            while (temp.firstChild) {
                container.appendChild(temp.firstChild);
            }
            
            // Плавное появление основного блока
            const contentBlock = container.querySelector('.knowledge-grid, .empty-state, .knowledge-list');
            if (contentBlock) {
                contentBlock.style.opacity = '0';
                contentBlock.style.transition = 'opacity 0.3s ease';
                requestAnimationFrame(() => {
                    contentBlock.style.opacity = '1';
                });
            }
            if (searchInput) searchInput.value = search;
        })
        .catch(error => {
            if (error.name === 'AbortError') return;
            pendingRequest = null;
            console.error('Ошибка:', error);
            container.innerHTML = `
                <div class="empty-state app-subpanel">
                    <div class="empty-emoji">❌</div>
                    <h3>Ошибка загрузки</h3>
                    <p>Попробуйте обновить страницу</p>
                </div>
            `;
        });
    }

    filterMine.addEventListener('click', function() {
        if (this.classList.contains(activeClass)) return;
        setActiveFilter(this);
        loadMaterials(currentFilter, currentSearch);
    });

    filterAll.addEventListener('click', function() {
        if (this.classList.contains(activeClass)) return;
        setActiveFilter(this);
        loadMaterials(currentFilter, currentSearch);
    });

    let searchTimeout = null;
    if (searchInput) {
        searchInput.addEventListener('input', function() {
            clearTimeout(searchTimeout);
            const query = this.value.trim();
            currentSearch = query;
            searchTimeout = setTimeout(() => {
                loadMaterials(currentFilter, currentSearch);
            }, 400);
        });
    }

    const urlParams = new URLSearchParams(window.location.search);
    const filterParam = urlParams.get('filter') || 'mine';
    const searchParam = urlParams.get('search') || '';
    currentFilter = filterParam;
    currentSearch = searchParam;

    const activeBtn = document.querySelector(`.filter-chip[data-filter="${filterParam}"]`);
    if (activeBtn) {
        setActiveFilter(activeBtn);
    } else {
        const defaultBtn = document.querySelector('.filter-chip[data-filter="mine"]');
        if (defaultBtn) setActiveFilter(defaultBtn);
    }

    if (searchInput) {
        searchInput.value = searchParam;
        if (searchParam) {
            setTimeout(() => {
                loadMaterials(currentFilter, currentSearch);
            }, 100);
        }
    }

    // Функции удаления
    function openKnowledgeDeleteModal(id, title) {
        knowledgeToDeleteId = id;
        knowledgeToDeleteTitle = title || 'материал';
        document.getElementById('deleteKnowledgeTitle').textContent = knowledgeToDeleteTitle;
        document.getElementById('deleteKnowledgeModal').classList.add('show');
        document.body.classList.add('no-scroll');
    }

    function closeKnowledgeDeleteModal() {
        document.getElementById('deleteKnowledgeModal').classList.remove('show');
        document.body.classList.remove('no-scroll');
        knowledgeToDeleteId = null;
    }

    window.openKnowledgeDeleteModal = openKnowledgeDeleteModal;
    window.closeKnowledgeDeleteModal = closeKnowledgeDeleteModal;

    const confirmBtn = document.getElementById('confirmDeleteKnowledgeBtn');
    if (confirmBtn) {
        confirmBtn.addEventListener('click', function() {
            if (!knowledgeToDeleteId) return;
            fetch(`/teacher/knowledge/${knowledgeToDeleteId}/delete/`, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': getCsrfToken(),
                    'Content-Type': 'application/x-www-form-urlencoded',
                },
                body: `csrfmiddlewaretoken=${getCsrfToken()}`
            })
            .then(response => {
                if (response.redirected) window.location.href = response.url;
                else window.location.reload();
            })
            .catch(error => {
                console.error('Ошибка:', error);
                alert('Произошла ошибка при удалении');
                closeKnowledgeDeleteModal();
            });
        });
    }

    const modal = document.getElementById('deleteKnowledgeModal');
    if (modal) {
        modal.addEventListener('click', function(e) {
            if (e.target === modal) closeKnowledgeDeleteModal();
        });
    }

    setTimeout(() => {
        document.querySelectorAll('.message').forEach(msg => {
            msg.style.transition = 'opacity 0.5s';
            msg.style.opacity = '0';
            setTimeout(() => msg.remove(), 500);
        });
    }, 5000);

    const savedTab = localStorage.getItem('teacherTab') || 'dashboard';
    const activeTabButton = document.querySelector(`[data-tab="${savedTab}"]`);
    if (activeTabButton) switchTab(savedTab, activeTabButton);

    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const tabName = this.dataset.tab;
            switchTab(tabName, this);
        });
    });
});

function getCsrfToken() {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let cookie of cookies) {
            const [name, value] = cookie.trim().split('=');
            if (name === 'csrftoken') {
                cookieValue = decodeURIComponent(value);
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