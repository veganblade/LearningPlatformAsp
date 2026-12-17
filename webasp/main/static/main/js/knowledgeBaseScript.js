/* ==========================================================================
   ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ И КОНСТАНТЫ
   ========================================================================== */

// Состояние навигации
let navigationState = {
    currentLevel: 'platforms',
    currentPlatform: null,
    currentSection: null,
    currentSubsection: null
};

// Текущие данные для модальных окон
let currentCourseId = null;
let currentCourseElement = null;

// Кэш заголовков
const titles = {
    platforms: {
        aveva: 'AVEVA',
        navisworks: 'Navisworks',
        tekla: 'TEKLA'
    },
    sections: {
        draw: 'DRAW',
        model: 'MODEL'
    },
    subsections: {
        tools: 'Инструменты AQUA',
        functions: 'Основной функционал',
        'tools-model': 'Инструменты AQUA 3D',
        'functions-model': 'Основной функционал 3D'
    }
};

// База данных для поиска
let searchDatabase = {};

// Навбар состояния
let hoverTimeout;
let activeDropdown = null;

// Данные для видеоплеера
const videoData = {
    'aqua-line': {
        title: 'AQUA Line: Создание линий в AVEVA',
        description: 'В этом уроке вы научитесь создавать прямые линии различных типов и стилей в программе AVEVA. Мы рассмотрим работу с координатами, углами и длинами, а также продвинутые настройки линий. Этот урок является основой для всех чертежных работ.',
        lesson: 'Урок 1 из 15',
        duration: '10:45',
        views: '1,234',
        tags: ['2D черчение', 'Начальный уровень', 'Инструменты', 'AVEVA', 'Проектирование', 'Линии', 'Координаты']
    },
    'aqua-circle': {
        title: 'AQUA Circle: Окружности и дуги',
        description: 'Освойте создание окружностей, дуг и эллипсов с заданными параметрами. Урок включает работу с радиусом, диаметром, точками касания и создание сложных геометрических форм.',
        lesson: 'Урок 2 из 15',
        duration: '12:30',
        views: '987',
        tags: ['2D черчение', 'Геометрия', 'Точность', 'Кривые', 'AVEVA', 'Окружности', 'Дуги']
    }
};

/* ==========================================================================
   ОСНОВНАЯ ИНИЦИАЛИЗАЦИЯ
   ========================================================================== */

document.addEventListener('DOMContentLoaded', function() {
    // Инициализация базы знаний
    initializeSearchDatabase();
    setupEventListeners();
    showLevel('platforms');
    updateBreadcrumbs();
    setupVideoPlayer();
    
    // Инициализация навбара
    initNavbar();
    
    // Инициализация системы курсов
    initCoursesSystem();
});

function initializeSearchDatabase() {
    searchDatabase = {
        platforms: [
            {
                id: 'aveva',
                name: 'AVEVA',
                type: 'platform',
                icon: '🏗️',
                description: 'Программное обеспечение для проектирования и моделирования'
            },
            {
                id: 'navisworks',
                name: 'Navisworks',
                type: 'platform',
                icon: '📐',
                description: 'Программа для анализа и координации проектов',
                status: 'development'
            },
            {
                id: 'tekla',
                name: 'TEKLA',
                type: 'platform',
                icon: '🔧',
                description: 'Программное обеспечение для стального моделирования',
                status: 'development'
            }
        ],
        sections: [
            {
                id: 'draw',
                name: 'DRAW',
                type: 'section',
                platform: 'aveva',
                icon: '✏️',
                description: 'Инструменты и функционал для работы с 2D чертежами'
            },
            {
                id: 'model',
                name: 'MODEL',
                type: 'section',
                platform: 'aveva',
                icon: '🏗️',
                description: 'Инструменты и функционал для 3D моделирования'
            }
        ],
        subsections: [
            {
                id: 'tools',
                name: 'Инструменты AQUA',
                type: 'subsection',
                platform: 'aveva',
                section: 'draw',
                icon: '🎨',
                description: '15 инструментов для работы с чертежами'
            },
            {
                id: 'functions',
                name: 'Основной функционал',
                type: 'subsection',
                platform: 'aveva',
                section: 'draw',
                icon: '⚙️',
                description: '8 основных функций работы с проектами'
            },
            {
                id: 'tools-model',
                name: 'Инструменты AQUA 3D',
                type: 'subsection',
                platform: 'aveva',
                section: 'model',
                icon: '🎨',
                description: '12 инструментов для 3D моделирования'
            },
            {
                id: 'functions-model',
                name: 'Основной функционал 3D',
                type: 'subsection',
                platform: 'aveva',
                section: 'model',
                icon: '⚙️',
                description: '6 основных функций для 3D проектов'
            }
        ]
    };
}

function setupEventListeners() {
    // Платформы
    document.querySelectorAll('.platform-card').forEach(card => {
        card.addEventListener('click', function() {
            const platform = this.dataset.platform;
            handlePlatformSelect(platform);
        });
    });
    
    // Разделы
    document.querySelectorAll('.section-card').forEach(card => {
        card.addEventListener('click', function() {
            const section = this.dataset.section;
            handleSectionSelect(section);
        });
    });
    
    // Подразделы
    document.querySelectorAll('.subsection-card .btn-open').forEach(btn => {
        btn.addEventListener('click', function() {
            const type = this.dataset.type;
            handleSubsectionSelect(type);
        });
    });
    
    // Настройка поиска
    setupSearch();
}

/* ==========================================================================
   СИСТЕМА НАВИГАЦИИ И ПОИСКА
   ========================================================================== */

// ПОИСК
function setupSearch() {
    const searchInput = document.getElementById('knowledge-search');
    const searchButton = document.getElementById('search-button');
    
    if (!searchInput) return;
    
    searchInput.addEventListener('input', function(e) {
        handleSearchInput(e.target.value);
    });
    
    document.addEventListener('click', function(e) {
        const searchResults = document.getElementById('search-results');
        if (searchResults && 
            !searchInput.contains(e.target) && 
            !searchResults.contains(e.target)) {
            hideSearchResults();
        }
    });
    
    searchInput.addEventListener('focus', function() {
        if (this.value.trim().length >= 1) {
            handleSearchInput(this.value);
        }
    });
    
    searchInput.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            hideSearchResults();
        }
        if (e.key === 'Enter') {
            const query = this.value.trim();
            if (query) {
                performSearch(query);
            }
        }
    });
    
    if (searchButton) {
        searchButton.addEventListener('click', function() {
            const query = searchInput.value.trim();
            if (query) {
                performSearch(query);
            }
        });
    }
}

function handleSearchInput(query) {
    if (!query || query.length < 1) {
        hideSearchResults();
        return;
    }
    
    const results = searchInDatabase(query.toLowerCase());
    showSearchResults(results, query);
}

function searchInDatabase(query) {
    const results = [];
    
    // Поиск по платформам
    searchDatabase.platforms.forEach(platform => {
        const nameMatch = platform.name.toLowerCase().includes(query);
        const descriptionMatch = platform.description.toLowerCase().includes(query);
        
        if (nameMatch || descriptionMatch) {
            results.push({
                ...platform,
                matchType: nameMatch ? 'name' : 'description',
                relevance: calculateRelevance(platform.name, platform.description, query)
            });
        }
    });
    
    // Поиск по разделам
    searchDatabase.sections.forEach(section => {
        const nameMatch = section.name.toLowerCase().includes(query);
        const descriptionMatch = section.description.toLowerCase().includes(query);
        
        if (nameMatch || descriptionMatch) {
            results.push({
                ...section,
                matchType: nameMatch ? 'name' : 'description',
                relevance: calculateRelevance(section.name, section.description, query)
            });
        }
    });
    
    // Поиск по подразделам
    searchDatabase.subsections.forEach(subsection => {
        const nameMatch = subsection.name.toLowerCase().includes(query);
        const descriptionMatch = subsection.description.toLowerCase().includes(query);
        
        if (nameMatch || descriptionMatch) {
            results.push({
                ...subsection,
                matchType: nameMatch ? 'name' : 'description',
                relevance: calculateRelevance(subsection.name, subsection.description, query)
            });
        }
    });
    
    return results.sort((a, b) => b.relevance - a.relevance);
}

function calculateRelevance(name, description, query) {
    let relevance = 0;
    
    if (name.toLowerCase() === query) {
        relevance += 100;
    }
    
    if (name.toLowerCase().startsWith(query)) {
        relevance += 50;
    }
    
    if (description.toLowerCase().includes(query)) {
        relevance += 10;
    }
    
    const words = query.split(' ');
    words.forEach(word => {
        if (name.toLowerCase().includes(word)) {
            relevance += 20;
        }
    });
    
    return relevance;
}

function showSearchResults(results, query) {
    const searchResults = document.getElementById('search-results');
    if (!searchResults) return;
    
    if (results.length === 0) {
        searchResults.innerHTML = `
            <div class="search-no-results">
                <div class="search-no-results-icon">🔍</div>
                <p class="search-no-results-text">Ничего не найдено по запросу: "${query}"</p>
            </div>
        `;
        searchResults.classList.add('active');
        return;
    }
    
    let html = `
        <div class="search-results-header">
            <h3 class="search-results-title">
                Найдено: <span class="search-results-count">${results.length}</span>
            </h3>
        </div>
    `;
    
    results.forEach((result, index) => {
        const highlightedName = highlightText(result.name, query);
        const highlightedDescription = highlightText(result.description, query);
        const path = getSearchResultPath(result);
        
        html += `
            <div class="search-result-item" data-index="${index}" data-type="${result.type}" data-id="${result.id}">
                <div class="search-result-icon">${result.icon}</div>
                <div class="search-result-content">
                    <h4 class="search-result-name">${highlightedName}</h4>
                    <p class="search-result-path">${path}</p>
                    <p class="search-result-description">${highlightedDescription}</p>
                </div>
                <div class="search-result-badge">${getTypeLabel(result.type)}</div>
            </div>
        `;
    });
    
    searchResults.innerHTML = html;
    searchResults.classList.add('active');
    
    document.querySelectorAll('.search-result-item').forEach(item => {
        item.addEventListener('click', function() {
            const type = this.dataset.type;
            const id = this.dataset.id;
            navigateToSearchResult(type, id);
            hideSearchResults();
        });
    });
}

function highlightText(text, query) {
    if (!query) return text;
    
    const lowerText = text.toLowerCase();
    const lowerQuery = query.toLowerCase();
    const startIndex = lowerText.indexOf(lowerQuery);
    
    if (startIndex === -1) {
        const words = query.split(' ');
        let result = text;
        
        words.forEach(word => {
            if (word.length > 2) {
                const regex = new RegExp(`(${word})`, 'gi');
                result = result.replace(regex, '<span class="search-highlight">$1</span>');
            }
        });
        
        return result;
    }
    
    const endIndex = startIndex + query.length;
    const before = text.substring(0, startIndex);
    const match = text.substring(startIndex, endIndex);
    const after = text.substring(endIndex);
    
    return `${before}<span class="search-highlight">${match}</span>${after}`;
}

function getSearchResultPath(result) {
    switch(result.type) {
        case 'platform':
            return 'База знаний → Платформы';
        case 'section':
            const platformName = titles.platforms[result.platform] || result.platform;
            return `База знаний → ${platformName} → Разделы`;
        case 'subsection':
            const platformName2 = titles.platforms[result.platform] || result.platform;
            const sectionName = titles.sections[result.section] || result.section;
            return `База знаний → ${platformName2} → ${sectionName} → Подразделы`;
        default:
            return 'База знаний';
    }
}

function getTypeLabel(type) {
    const labels = {
        'platform': 'Платформа',
        'section': 'Раздел',
        'subsection': 'Подраздел'
    };
    return labels[type] || 'Элемент';
}

function navigateToSearchResult(type, id) {
    switch(type) {
        case 'platform':
            if (id === 'aveva') {
                selectPlatform(id);
            } else {
                alert(`Платформа "${titles.platforms[id]}" находится в разработке`);
            }
            break;
            
        case 'section':
            const section = searchDatabase.sections.find(s => s.id === id);
            if (section) {
                selectSection(id, section.platform);
            }
            break;
            
        case 'subsection':
            const subsection = searchDatabase.subsections.find(s => s.id === id);
            if (subsection) {
                openDetail(id, subsection.platform, subsection.section);
            }
            break;
    }
    
    const searchInput = document.getElementById('knowledge-search');
    if (searchInput) {
        searchInput.value = '';
    }
}

function hideSearchResults() {
    const searchResults = document.getElementById('search-results');
    if (searchResults) {
        searchResults.classList.remove('active');
    }
}

function performSearch(query) {
    const results = searchInDatabase(query.toLowerCase());
    
    if (results.length > 0) {
        const firstResult = results[0];
        navigateToSearchResult(firstResult.type, firstResult.id);
    } else {
        alert(`Ничего не найдено по запросу: "${query}"`);
    }
    
    hideSearchResults();
}

// НАВИГАЦИЯ
function showLevel(level) {
    document.querySelectorAll('.level-container').forEach(container => {
        container.classList.remove('active');
        container.style.display = 'none';
    });
    
    const levelElement = document.getElementById(`${level}-level`);
    if (levelElement) {
        levelElement.style.display = 'block';
        setTimeout(() => {
            levelElement.classList.add('active');
        }, 10);
    }
    
    navigationState.currentLevel = level;
    updateBreadcrumbs();
    hideSearchResults();
}

function handlePlatformSelect(platform) {
    if (platform === 'aveva') {
        selectPlatform(platform);
    } else {
        alert(`Платформа "${titles.platforms[platform]}" находится в разработке`);
    }
}

function handleSectionSelect(section) {
    selectSection(section, navigationState.currentPlatform);
}

function handleSubsectionSelect(type) {
    openDetail(type, navigationState.currentPlatform, navigationState.currentSection);
}

function selectPlatform(platform) {
    navigationState.currentPlatform = platform;
    navigationState.currentSection = null;
    navigationState.currentSubsection = null;
    
    const platformTitle = document.getElementById('current-platform-title');
    if (platformTitle) {
        platformTitle.textContent = titles.platforms[platform];
    }
    
    showLevel('sections');
}

function selectSection(section, platform) {
    if (platform) {
        navigationState.currentPlatform = platform;
    }
    
    navigationState.currentSection = section;
    navigationState.currentSubsection = null;
    
    const sectionTitle = document.getElementById('current-section-title');
    const sectionDescription = document.getElementById('current-section-description');
    
    if (sectionTitle && sectionDescription) {
        sectionTitle.textContent = titles.sections[section];
        sectionDescription.textContent = section === 'draw' 
            ? 'Инструменты и функционал для работы с 2D чертежами'
            : 'Инструменты и функционал для 3D моделирования';
    }
    
    showLevel('subsections');
}

function openDetail(type, platform, section) {
    if (platform) {
        navigationState.currentPlatform = platform;
    }
    if (section) {
        navigationState.currentSection = section;
    }
    
    navigationState.currentSubsection = type;
    
    let title = '';
    let subtitle = '';
    
    if (type === 'tools') {
        title = 'Инструменты AQUA';
        subtitle = '15 инструментов для работы с чертежами';
    } else if (type === 'functions') {
        title = 'Основной функционал';
        subtitle = '8 основных функций работы с проектами';
    } else if (type === 'tools-model') {
        title = 'Инструменты AQUA 3D';
        subtitle = '12 инструментов для 3D моделирования';
    } else if (type === 'functions-model') {
        title = 'Основной функционал 3D';
        subtitle = '6 основных функций для 3D проектов';
    }
    
    const detailTitle = document.getElementById('detail-title');
    const detailSubtitle = document.getElementById('detail-subtitle');
    
    if (detailTitle && detailSubtitle) {
        detailTitle.textContent = title;
        detailSubtitle.textContent = subtitle;
    }
    
    loadDetailContent(type);
    showLevel('detail');
}

function loadDetailContent(type) {
    const detailContent = document.getElementById('detail-content');
    if (!detailContent) return;
    
    let templateId = '';
    
    if (!type) {
        detailContent.innerHTML = '<p>Ошибка: тип контента не указан</p>';
        return;
    }
    
    if (type.includes('tools')) {
        templateId = 'tools-template';
    } else if (type.includes('functions')) {
        templateId = 'functions-template';
    } else {
        detailContent.innerHTML = '<p>Контент не найден</p>';
        return;
    }
    
    const template = document.getElementById(templateId);
    if (template) {
        const content = template.content.cloneNode(true);
        detailContent.innerHTML = '';
        detailContent.appendChild(content);
    } else {
        detailContent.innerHTML = '<p>Шаблон не найден</p>';
    }
}

// ХЛЕБНЫЕ КРОШКИ
function updateBreadcrumbs() {
    const breadcrumbs = document.getElementById('breadcrumbs');
    if (!breadcrumbs) return;
    
    let html = '';
    
    if (navigationState.currentLevel === 'platforms') {
        html = `<span class="breadcrumb-current">База знаний</span>`;
    } else {
        html = `<span class="breadcrumb-item" onclick="goToLevel('platforms')">База знаний</span>`;
    }
    
    if (navigationState.currentPlatform && navigationState.currentLevel !== 'platforms') {
        html += `<span class="breadcrumb-separator">/</span>`;
        
        if (navigationState.currentLevel === 'sections') {
            html += `<span class="breadcrumb-current">${titles.platforms[navigationState.currentPlatform]}</span>`;
        } else {
            html += `<span class="breadcrumb-item" onclick="goToLevel('sections')">${titles.platforms[navigationState.currentPlatform]}</span>`;
        }
    }
    
    if (navigationState.currentSection && navigationState.currentLevel !== 'sections') {
        html += `<span class="breadcrumb-separator">/</span>`;
        
        if (navigationState.currentLevel === 'subsections') {
            html += `<span class="breadcrumb-current">${titles.sections[navigationState.currentSection]}</span>`;
        } else {
            html += `<span class="breadcrumb-item" onclick="goToLevel('subsections')">${titles.sections[navigationState.currentSection]}</span>`;
        }
    }
    
    if (navigationState.currentSubsection && navigationState.currentLevel === 'detail') {
        html += `<span class="breadcrumb-separator">/</span>`;
        
        let subsectionTitle = '';
        if (navigationState.currentSubsection === 'tools') {
            subsectionTitle = 'Инструменты AQUA';
        } else if (navigationState.currentSubsection === 'functions') {
            subsectionTitle = 'Основной функционал';
        } else if (navigationState.currentSubsection === 'tools-model') {
            subsectionTitle = 'Инструменты AQUA 3D';
        } else if (navigationState.currentSubsection === 'functions-model') {
            subsectionTitle = 'Основной функционал 3D';
        }
        
        html += `<span class="breadcrumb-current">${subsectionTitle}</span>`;
    }
    
    breadcrumbs.innerHTML = html;
}

window.goToLevel = function(level) {
    switch(level) {
        case 'platforms':
            navigationState.currentPlatform = null;
            navigationState.currentSection = null;
            navigationState.currentSubsection = null;
            showLevel('platforms');
            break;
            
        case 'sections':
            if (navigationState.currentPlatform) {
                navigationState.currentSection = null;
                navigationState.currentSubsection = null;
                showLevel('sections');
            }
            break;
            
        case 'subsections':
            if (navigationState.currentSection) {
                navigationState.currentSubsection = null;
                showLevel('subsections');
            }
            break;
    }
};

/* ==========================================================================
   ВИДЕОПЛЕЕР
   ========================================================================== */

function setupVideoPlayer() {
    const videoModal = document.getElementById('video-player-modal');
    const closeModalBtn = document.getElementById('close-video-modal');
    const videoPlayer = document.getElementById('main-video-player');
    const playButton = document.getElementById('play-button');
    const videoOverlay = document.querySelector('.video-player-overlay');
    const videoTitle = document.getElementById('video-player-title');
    const videoDescription = document.getElementById('video-description');
    const videoLessonNumber = document.getElementById('video-lesson-number');
    const videoDuration = document.getElementById('video-duration');
    const videoViews = document.getElementById('video-views');
    const videoTags = document.getElementById('video-tags');
    
    if (!videoModal) return;
    
    function openVideoPlayer(videoKey) {
        const video = videoData[videoKey];
        
        if (!video) {
            setVideoData({
                title: 'Видеоурок готовится',
                description: 'Этот видеоурок находится в разработке. Скоро он будет доступен для просмотра.',
                lesson: 'Урок в разработке',
                duration: '00:00',
                views: '0',
                tags: ['В разработке', 'Скоро', 'AVEVA', 'Обновление']
            });
        } else {
            setVideoData(video);
        }
        
        videoModal.style.display = 'flex';
        
        setTimeout(() => {
            videoModal.classList.add('active');
            document.body.style.overflow = 'hidden';
            
            if (videoOverlay) {
                videoOverlay.classList.remove('hidden');
            }
        }, 10);
    }
    
    function setVideoData(video) {
        if (videoTitle) videoTitle.textContent = video.title;
        if (videoDescription) videoDescription.innerHTML = `<p>${video.description}</p>`;
        if (videoLessonNumber) videoLessonNumber.textContent = video.lesson;
        if (videoDuration) videoDuration.textContent = video.duration;
        if (videoViews) videoViews.textContent = video.views;
        
        updateVideoTags(video.tags);
    }
    
    function updateVideoTags(tags) {
        if (!videoTags) return;
        
        const tagsContainer = videoTags.querySelector('.tags-container');
        if (!tagsContainer) return;
        
        tagsContainer.innerHTML = '';
        
        tags.forEach(tag => {
            const tagElement = document.createElement('span');
            tagElement.className = 'tag';
            tagElement.textContent = tag;
            tagsContainer.appendChild(tagElement);
        });
    }
    
    function closeVideoPlayer() {
        videoModal.classList.add('closing');
        videoModal.classList.remove('active');
        
        setTimeout(() => {
            videoModal.classList.remove('closing');
            videoModal.style.display = 'none';
            document.body.style.overflow = '';
            
            if (videoPlayer) {
                videoPlayer.pause();
                videoPlayer.currentTime = 0;
            }
        }, 600);
    }
    
    if (playButton && videoPlayer && videoOverlay) {
        playButton.addEventListener('click', function() {
            videoPlayer.play();
            videoOverlay.classList.add('hidden');
        });
    }
    
    if (videoPlayer && videoOverlay) {
        videoPlayer.addEventListener('play', function() {
            videoOverlay.classList.add('hidden');
        });
        
        videoPlayer.addEventListener('pause', function() {
            videoOverlay.classList.remove('hidden');
        });
    }
    
    document.addEventListener('click', function(e) {
        let target = e.target;
        
        if (target.tagName === 'SPAN' || target.tagName === 'EM' || target.tagName === 'STRONG') {
            target = target.closest('.btn-learn');
        }
        
        if (target && target.classList.contains('btn-learn')) {
            e.preventDefault();
            e.stopPropagation();
            
            const videoKey = target.getAttribute('data-tool') || 
                            target.getAttribute('data-function');
            
            if (videoKey) {
                openVideoPlayer(videoKey);
            } else {
                const item = target.closest('.detail-item');
                if (item) {
                    const titleElement = item.querySelector('.item-title');
                    if (titleElement) {
                        const title = titleElement.textContent;
                        openVideoPlayer(title.toLowerCase().replace(/\s+/g, '-'));
                    }
                }
            }
            
            return false;
        }
    });
    
    if (closeModalBtn) {
        closeModalBtn.addEventListener('click', closeVideoPlayer);
    }
    
    videoModal.addEventListener('click', function(e) {
        if (e.target.classList.contains('modal-overlay')) {
            closeVideoPlayer();
        }
    });
    
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape' && videoModal.classList.contains('active')) {
            closeVideoPlayer();
        }
    });
    
    document.querySelectorAll('.material-item').forEach(item => {
        item.addEventListener('click', function(e) {
            e.preventDefault();
            const materialName = this.querySelector('.material-name').textContent;
            console.log('Открываем материал:', materialName);
        });
    });
}

/* ==========================================================================
   НАВБАР
   ========================================================================== */

function initNavbar() {
    const mainNavbar = document.getElementById('main-navbar');
    const educationDropdown = document.getElementById('education-dropdown');
    const knowledgeDropdown = document.getElementById('knowledge-base-dropdown');
    const educationPanel = document.querySelector('.education-panel');
    const knowledgePanel = document.querySelector('.knowledge-panel');
    
    if (!mainNavbar || !educationDropdown || !educationPanel) return;
    
    function closeAllPanels() {
        if (educationPanel) {
            educationPanel.classList.remove('active');
            const arrow = educationDropdown?.querySelector('.dropdown-arrow');
            if (arrow) arrow.style.transform = 'rotate(0deg)';
        }
        
        if (knowledgePanel) {
            knowledgePanel.classList.remove('active');
            const arrow = knowledgeDropdown?.querySelector('.dropdown-arrow');
            if (arrow) arrow.style.transform = 'rotate(0deg)';
        }
        
        mainNavbar.style.backgroundColor = '#0B0C10';
        activeDropdown = null;
    }
    
    function openPanel(dropdown, panel, isEducation = false) {
        closeAllPanels();
        
        panel.classList.add('active');
        
        const arrow = dropdown.querySelector('.dropdown-arrow');
        if (arrow) arrow.style.transform = 'rotate(180deg)';
        
        if (isEducation) {
            mainNavbar.style.backgroundColor = '#23232a';
        }
        
        activeDropdown = dropdown;
    }
    
    if (educationDropdown && educationPanel) {
        educationDropdown.addEventListener('mouseenter', function() {
            clearTimeout(hoverTimeout);
            openPanel(educationDropdown, educationPanel, true);
        });
        
        educationDropdown.addEventListener('mouseleave', function(e) {
            const relatedTarget = e.relatedTarget;
            const isOverPanel = educationPanel.contains(relatedTarget) || 
                               (relatedTarget && relatedTarget.closest('.education-panel'));
            
            if (!isOverPanel) {
                hoverTimeout = setTimeout(closeAllPanels, 300);
            }
        });
        
        educationPanel.addEventListener('mouseenter', function() {
            clearTimeout(hoverTimeout);
        });
        
        educationPanel.addEventListener('mouseleave', function(e) {
            const relatedTarget = e.relatedTarget;
            const isOverDropdown = educationDropdown.contains(relatedTarget) || 
                                  (relatedTarget && relatedTarget.closest('#education-dropdown'));
            
            if (!isOverDropdown) {
                hoverTimeout = setTimeout(closeAllPanels, 300);
            }
        });
    }
    
    if (knowledgeDropdown && knowledgePanel) {
        knowledgeDropdown.addEventListener('mouseenter', function() {
            clearTimeout(hoverTimeout);
            openPanel(knowledgeDropdown, knowledgePanel, false);
        });
        
        knowledgeDropdown.addEventListener('mouseleave', function(e) {
            const relatedTarget = e.relatedTarget;
            const isOverPanel = knowledgePanel.contains(relatedTarget) || 
                               (relatedTarget && relatedTarget.closest('.knowledge-panel'));
            
            if (!isOverPanel) {
                hoverTimeout = setTimeout(closeAllPanels, 300);
            }
        });
        
        knowledgePanel.addEventListener('mouseenter', function() {
            clearTimeout(hoverTimeout);
        });
        
        knowledgePanel.addEventListener('mouseleave', function(e) {
            const relatedTarget = e.relatedTarget;
            const isOverDropdown = knowledgeDropdown.contains(relatedTarget) || 
                                  (relatedTarget && relatedTarget.closest('#knowledge-base-dropdown'));
            
            if (!isOverDropdown) {
                hoverTimeout = setTimeout(closeAllPanels, 300);
            }
        });
    }
    
    document.addEventListener('click', function(e) {
        if (!mainNavbar.contains(e.target)) {
            closeAllPanels();
        }
    });
    
    window.addEventListener('scroll', function() {
        closeAllPanels();
    });
}

/* ==========================================================================
   СИСТЕМА КУРСОВ
   ========================================================================== */

function initCoursesSystem() {
    const enrollButtons = document.querySelectorAll('.enroll-button');
    const enrollModal = document.getElementById('enroll-modal');
    
    if (!enrollModal) return;
    
    enrollButtons.forEach(button => {
        button.addEventListener('click', function(e) {
            e.preventDefault();
            e.stopPropagation();
            const courseId = this.getAttribute('data-course-id');
            showEnrollModal(courseId, this);
        });
    });
    
    enrollModal.addEventListener('click', function(e) {
        if (e.target.classList.contains('modal-overlay')) {
            closeEnrollModal();
        }
    });
    
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            closeEnrollModal();
        }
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
    if (!courseCard) return;
    
    const courseTitle = courseCard.querySelector('h3')?.textContent?.trim() || 'Название курса';
    const courseDescription = courseCard.querySelector('.course-description')?.textContent?.trim() || 'Описание курса';
    
    const infoRows = courseCard.querySelectorAll('.info-row span');
    let courseTeacher = 'Не указан';
    let courseCategory = 'Общее';
    
    if (infoRows.length >= 2) {
        const categoryText = infoRows[0].textContent.trim();
        const teacherText = infoRows[1].textContent.trim();
        
        if (categoryText.includes('Категория:')) {
            courseCategory = categoryText.replace('Категория:', '').trim();
        }
        if (teacherText.includes('Преподаватель:')) {
            courseTeacher = teacherText.replace('Преподаватель:', '').trim();
        }
    }
    
    const levelBadge = courseCard.querySelector('.level-badge');
    const courseLevel = levelBadge?.textContent.trim() || 'Начальный';
    
    document.getElementById('enroll-course-title').textContent = courseTitle;
    document.getElementById('enroll-course-description').textContent = courseDescription;
    document.getElementById('enroll-course-teacher').textContent = courseTeacher;
    document.getElementById('enroll-course-level').textContent = courseLevel;
    document.getElementById('enroll-course-category').textContent = courseCategory;
    
    currentCourseId = courseId;
    currentCourseElement = element;
    
    const modal = document.getElementById('enroll-modal');
    modal.style.display = 'block';
    setTimeout(() => {
        modal.style.opacity = '1';
        modal.style.transform = 'scale(1)';
    }, 10);
}

function closeEnrollModal() {
    const modal = document.getElementById('enroll-modal');
    modal.style.opacity = '0';
    modal.style.transform = 'scale(0.95)';
    
    setTimeout(() => {
        modal.style.display = 'none';
        document.getElementById('enroll-success').style.display = 'none';
        document.getElementById('enroll-form').style.display = 'block';
        currentCourseId = null;
        currentCourseElement = null;
    }, 300);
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
    button.innerHTML = '<span class="spinner"></span> Запись...';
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
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        return response.json();
    })
    .then(data => {
        if (data.success) {
            document.getElementById('enroll-form').style.display = 'none';
            document.getElementById('enroll-success').style.display = 'block';
            
            button.disabled = false;
            button.innerHTML = 'Открыть';
            button.style.background = '#2f2fa2';
            button.style.opacity = '1';
            
            button.onclick = null;
            
            button.onclick = function(e) {
                e.preventDefault();
                window.location.href = `/course/study/${currentCourseId}/`;
            };
            
            setTimeout(closeEnrollModal, 2000);
            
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

// Экспорт функций для использования в HTML
window.showEnrollModal = showEnrollModal;
window.closeEnrollModal = closeEnrollModal;
window.confirmEnrollment = confirmEnrollment;