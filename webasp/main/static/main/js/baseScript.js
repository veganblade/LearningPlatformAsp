/*------------------------------------ GLAVNAYA_STRANISCA-----------------------------------------------*/
document.addEventListener('DOMContentLoaded', function () {
    console.log('🎯 Инициализация навбара и профиля пользователя');

    // ============ ИСПРАВЛЕНИЕ ДВУХ БУКВ В АВАТАРКЕ ============
    console.log('🔤 Исправляем отображение двух букв в аватарках');

    function updateAvatarInitials() {
        // Получаем элементы аватарок
        const smallAvatarElement = document.querySelector('.user-avatar .avatar-initials');
        const largeAvatarElement = document.querySelector('.user-avatar-large .avatar-initials-large');

        const smallAvatar = smallAvatarElement || document.querySelector('.avatar-initials');
        const largeAvatar = largeAvatarElement || document.querySelector('.avatar-initials-large');

        if (!smallAvatar && !largeAvatar) {
            console.log('❌ Аватарки не найдены в DOM');
            return;
        }

        // ПРЯМОЕ ЧТЕНИЕ ИЗ Django ШАБЛОНА
        // Используем данные из data-атрибутов которые ВЫ добавили в HTML
        const userLastName = document.body.getAttribute('data-user-last-name') || '';
        const userFirstName = document.body.getAttribute('data-user-first-name') || '';
        const userEmail = document.body.getAttribute('data-user-email') || '';

        console.log('📊 Django данные:', {
            lastName: userLastName,
            firstName: userFirstName,
            email: userEmail
        });

        // Функция для получения реальных инициалов
        function getRealInitials(lastName, firstName, email) {
            let letters = '';

            // Ваш приоритет: сначала фамилия, потом имя
            if (lastName && lastName.trim().length > 0) {
                letters += lastName.trim().charAt(0).toUpperCase();
            }

            if (firstName && firstName.trim().length > 0) {
                letters += firstName.trim().charAt(0).toUpperCase();
            }

            // Если нет ни фамилии ни имени, используем email
            if (letters.length === 0 && email && email.trim().length > 0) {
                // Берем первые две буквы из email
                const emailClean = email.trim();
                if (emailClean.length >= 2) {
                    letters = emailClean.substring(0, 2).toUpperCase();
                } else if (emailClean.length === 1) {
                    letters = emailClean.charAt(0).toUpperCase() + 'X';
                }
            }

            // Если всё равно пусто, используем "U" для User
            if (letters.length === 0) {
                letters = 'U';
            }

            return letters;
        }

        const initials = getRealInitials(userLastName, userFirstName, userEmail);
        console.log('🔤 Реальные инициалы пользователя:', initials);

        // Обновляем обе аватарки
        if (smallAvatar && initials.length > 0) {
            smallAvatar.textContent = initials;
            console.log('✅ Маленькая аватарка обновлена:', initials);
        }

        if (largeAvatar && initials.length > 0) {
            largeAvatar.textContent = initials;
            console.log('✅ Большая аватарка обновлена:', initials);
        }

        return initials;
    }

    // ============ НАВБАР С ПАНЕЛЯМИ ============
    const navbar = document.getElementById('main-navbar');
    const educationDropdown = document.getElementById('education-dropdown');
    const knowledgeDropdown = document.getElementById('knowledge-base-dropdown');
    const educationPanel = document.querySelector('.education-panel');
    const knowledgePanel = document.querySelector('.knowledge-panel');

    let hoverTimeout;
    let activeDropdown = null;

    // Функция для закрытия всех панелей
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
        // Возвращаем стандартный фон навбара
        navbar.style.backgroundColor = '';
        activeDropdown = null;
    }

    // Функция для открытия панели
    function openPanel(dropdown, panel, isEducation = false) {
        // Закрываем все панели сначала
        closeAllPanels();
        // Открываем нужную панель
        panel.classList.add('active');
        // Поворачиваем стрелку
        const arrow = dropdown.querySelector('.dropdown-arrow');
        if (arrow) arrow.style.transform = 'rotate(180deg)';
        // Для панели обучения меняем фон навбара
        if (isEducation) {
            const surfaceColor = getComputedStyle(document.body)
                .getPropertyValue('--bg-surface')
                .trim();

            navbar.style.backgroundColor = surfaceColor;
        }
        activeDropdown = dropdown;
    }

    // Обработчики для "ОБУЧЕНИЯ"
    if (educationDropdown && educationPanel) {
        educationDropdown.addEventListener('mouseenter', function () {
            clearTimeout(hoverTimeout);
            openPanel(educationDropdown, educationPanel, true);
        });

        educationDropdown.addEventListener('mouseleave', function (e) {
            const relatedTarget = e.relatedTarget;
            const isOverPanel = educationPanel.contains(relatedTarget) ||
                (relatedTarget && relatedTarget.closest('.education-panel'));
            if (!isOverPanel) {
                hoverTimeout = setTimeout(closeAllPanels, 300);
            }
        });

        educationPanel.addEventListener('mouseenter', function () {
            clearTimeout(hoverTimeout);
        });

        educationPanel.addEventListener('mouseleave', function (e) {
            const relatedTarget = e.relatedTarget;
            const isOverDropdown = educationDropdown.contains(relatedTarget) ||
                (relatedTarget && relatedTarget.closest('#education-dropdown'));
            if (!isOverDropdown) {
                hoverTimeout = setTimeout(closeAllPanels, 300);
            }
        });
    }

    // Обработчики для "БАЗЫ ЗНАНИЙ"
    if (knowledgeDropdown && knowledgePanel) {
        knowledgeDropdown.addEventListener('mouseenter', function () {
            clearTimeout(hoverTimeout);
            openPanel(knowledgeDropdown, knowledgePanel, false);
        });

        knowledgeDropdown.addEventListener('mouseleave', function (e) {
            const relatedTarget = e.relatedTarget;
            const isOverPanel = knowledgePanel.contains(relatedTarget) ||
                (relatedTarget && relatedTarget.closest('.knowledge-panel'));
            if (!isOverPanel) {
                hoverTimeout = setTimeout(closeAllPanels, 300);
            }
        });

        knowledgePanel.addEventListener('mouseenter', function () {
            clearTimeout(hoverTimeout);
        });

        knowledgePanel.addEventListener('mouseleave', function (e) {
            const relatedTarget = e.relatedTarget;
            const isOverDropdown = knowledgeDropdown.contains(relatedTarget) ||
                (relatedTarget && relatedTarget.closest('#knowledge-base-dropdown'));
            if (!isOverDropdown) {
                hoverTimeout = setTimeout(closeAllPanels, 300);
            }
        });
    }

    // Закрытие при клике вне навбара
    document.addEventListener('click', function (e) {
        if (!navbar.contains(e.target)) {
            closeAllPanels();
        }
    });

    // Закрытие при скролле
    window.addEventListener('scroll', function () {
        closeAllPanels();
    });

    // ============ УПРАВЛЕНИЕ ПРОФИЛЕМ ПОЛЬЗОВАТЕЛЯ ============
    console.log('👤 Инициализация профиля пользователя');

    const userProfileWrapper = document.querySelector('.user-profile-wrapper');
    const userAvatarNameContainer = document.querySelector('.user-avatar-name-container');
    const userDropdownMenu = document.querySelector('.user-dropdown-menu');
    const logoutModal = document.getElementById('logout-modal');
    const logoutCancelBtn = document.querySelector('.logout-modal-btn-cancel');
    const logoutConfirmForm = document.getElementById('logout-form-final');

    if (userProfileWrapper && userAvatarNameContainer && userDropdownMenu) {
        let isMenuOpen = false;
        let closeTimeout;

        // ОТКРЫТИЕ МЕНЮ ПРИ НАВЕДЕНИИ НА ВСЮ ОБЛАСТЬ (аватарка + имя)
        userAvatarNameContainer.addEventListener('mouseenter', openUserMenu);

        // Открытие меню при клике на всю область (для мобильных)
        userAvatarNameContainer.addEventListener('click', function (e) {
            if (window.innerWidth <= 768) {
                e.stopPropagation();
                if (isMenuOpen) {
                    closeUserMenu();
                } else {
                    openUserMenu();
                }
            }
        });

        // Закрытие меню при уходе с области профиля
        userProfileWrapper.addEventListener('mouseleave', function (e) {
            if (isMenuOpen) {
                closeTimeout = setTimeout(closeUserMenu, 300);
            }
        });

        // Отмена закрытия при наведении на меню
        userDropdownMenu.addEventListener('mouseenter', function () {
            if (closeTimeout) {
                clearTimeout(closeTimeout);
            }
        });

        // Закрытие меню при уходе с меню
        userDropdownMenu.addEventListener('mouseleave', function (e) {
            const relatedTarget = e.relatedTarget;
            const isOverProfile = userProfileWrapper.contains(relatedTarget) ||
                (relatedTarget && relatedTarget.closest('.user-profile-wrapper'));
            if (!isOverProfile) {
                closeTimeout = setTimeout(closeUserMenu, 300);
            }
        });

        // Закрытие меню при клике вне области
        document.addEventListener('click', function (e) {
            if (isMenuOpen && !userProfileWrapper.contains(e.target)) {
                closeUserMenu();
            }
        });

        // Закрытие меню при нажатии ESC
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape' && isMenuOpen) {
                closeUserMenu();
            }
        });

        // ============ ОБРАБОТКА КНОПКИ ВЫХОДА ============
        // Находим форму выхода в ДРОПДАУН МЕНЮ
        const logoutButtonInMenu = userDropdownMenu.querySelector('.logout-form button[type="submit"]');
        if (logoutButtonInMenu) {
            console.log('✅ Найдена кнопка выхода в меню');

            // Заменяем стандартное поведение кнопки
            logoutButtonInMenu.addEventListener('click', function (e) {
                e.preventDefault(); // Отменяем стандартную отправку
                e.stopPropagation(); // Останавливаем всплытие
                console.log('🖱️ Клик по кнопке "Выйти" в меню');
                closeUserMenu(); // Закрываем меню
                openLogoutModal(); // Открываем модальное окно
            });

            // Меняем тип на button чтобы форма не отправлялась при клике
            logoutButtonInMenu.type = 'button';
        } else {
            console.log('❌ Кнопка выхода в меню не найдена');

            // Попробуем найти форму выхода в документе
            const logoutFormInDoc = document.querySelector('.logout-form');
            if (logoutFormInDoc) {
                const logoutBtn = logoutFormInDoc.querySelector('button[type="submit"]');
                if (logoutBtn) {
                    logoutBtn.addEventListener('click', function (e) {
                        e.preventDefault();
                        closeUserMenu();
                        openLogoutModal();
                    });
                    logoutBtn.type = 'button';
                }
            }
        }

        // Функции
        function openUserMenu() {
            console.log('📱 Открываем меню пользователя');
            if (closeTimeout) clearTimeout(closeTimeout);
            isMenuOpen = true;
            userDropdownMenu.style.opacity = '1';
            userDropdownMenu.style.visibility = 'visible';
            userDropdownMenu.style.transform = 'translateY(0)';

            // Добавляем анимацию для всей области
            userAvatarNameContainer.style.background = 'rgba(255, 255, 255, 0.15)';
        }

        function closeUserMenu() {
            console.log('📱 Закрываем меню пользователя');
            isMenuOpen = false;
            userDropdownMenu.style.opacity = '0';
            userDropdownMenu.style.visibility = 'hidden';
            userDropdownMenu.style.transform = 'translateY(10px)';

            // Возвращаем нормальный фон
            userAvatarNameContainer.style.background = '';
        }

        // Функции для модального окна выхода
        function openLogoutModal() {
            console.log('🚪 Открываем модальное окно выхода');
            logoutModal.classList.add('active');
            document.body.style.overflow = 'hidden'; // Блокируем скролл страницы
        }

        function closeLogoutModal() {
            console.log('🚪 Закрываем модальное окно выхода');
            logoutModal.classList.remove('active');
            document.body.style.overflow = ''; // Восстанавливаем скролл
        }

        // Обработчики для модального окна
        if (logoutCancelBtn) {
            logoutCancelBtn.addEventListener('click', closeLogoutModal);
        }

        if (logoutConfirmForm) {
            // Оставляем стандартное поведение формы (отправка на сервер)
            logoutConfirmForm.addEventListener('submit', function () {
                console.log('✅ Подтвержден выход из системы');
                // Форма отправится на сервер автоматически
            });
        }

        // Закрытие модального окна при клике вне его
        logoutModal.addEventListener('click', function (e) {
            if (e.target === logoutModal) {
                closeLogoutModal();
            }
        });

        // Закрытие модального окна при нажатии ESC
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape' && logoutModal.classList.contains('active')) {
                closeLogoutModal();
            }
        });

        // Закрытие меню при открытии панели обучения
        if (educationPanel) {
            educationPanel.addEventListener('mouseenter', function () {
                if (isMenuOpen) {
                    closeUserMenu();
                }
            });
        }

        if (knowledgePanel) {
            knowledgePanel.addEventListener('mouseenter', function () {
                if (isMenuOpen) {
                    closeUserMenu();
                }
            });
        }
    }

    // ============ КАРУСЕЛЬ С ФОТОГРАФИЯМИ ============
    console.log('🎠 Инициализация карусели');

    const carousel = {
        slides: document.querySelectorAll('.carousel-slide'),
        strips: document.querySelectorAll('.progress-strip'),
        stripFills: document.querySelectorAll('.strip-fill'),

        currentSlide: 0,
        totalSlides: 5,
        slideDuration: 5000,
        animationFrameId: null,
        isPaused: false,
        animationStartTime: null,

        init() {
            this.setActiveSlide(0);
            this.startAutoPlay();

            // События для полосок
            this.strips.forEach((strip, index) => {
                strip.addEventListener('click', () => {
                    this.stopAnimation();
                    this.setActiveSlide(index);
                    this.startAutoPlay();
                });
            });

            // Управление с клавиатуры
            document.addEventListener('keydown', (e) => {
                switch (e.key) {
                    case 'ArrowLeft':
                        e.preventDefault();
                        this.stopAnimation();
                        this.prevSlide();
                        this.startAutoPlay();
                        break;
                    case 'ArrowRight':
                        e.preventDefault();
                        this.stopAnimation();
                        this.nextSlide();
                        this.startAutoPlay();
                        break;
                    case ' ':
                        e.preventDefault();
                        if (this.isPaused) {
                            this.resumeAutoPlay();
                        } else {
                            this.pauseAutoPlay();
                        }
                        break;
                }
            });
        },

        setActiveSlide(index) {
            // Останавливаем текущую анимацию
            this.stopAnimation();

            // Убираем активный класс у всех слайдов и полосок
            this.slides.forEach(slide => slide.classList.remove('active'));
            this.strips.forEach(strip => {
                strip.classList.remove('active');
                const fill = strip.querySelector('.strip-fill');
                if (fill) {
                    fill.style.width = '0%';
                }
            });

            // Устанавливаем новый активный слайд
            this.currentSlide = index;
            this.slides[index].classList.add('active');
            this.strips[index].classList.add('active');
        },

        startAutoPlay() {
            if (this.animationFrameId) {
                cancelAnimationFrame(this.animationFrameId);
            }

            this.isPaused = false;
            this.animationStartTime = Date.now();
            this.animateStripFill();
        },

        stopAnimation() {
            if (this.animationFrameId) {
                cancelAnimationFrame(this.animationFrameId);
                this.animationFrameId = null;
            }
        },

        animateStripFill() {
            if (this.isPaused) return;

            const activeFill = this.strips[this.currentSlide].querySelector('.strip-fill');
            if (!activeFill) return;

            const currentTime = Date.now();
            const elapsed = currentTime - this.animationStartTime;
            const progress = Math.min(elapsed / this.slideDuration, 1);

            // Обновляем ширину заполнения
            activeFill.style.width = `${progress * 100}%`;

            // Если анимация не закончена, продолжаем
            if (progress < 1) {
                this.animationFrameId = requestAnimationFrame(() => this.animateStripFill());
            } else {
                // Анимация закончена, переключаем слайд
                this.stopAnimation();
                this.nextSlide();
                this.startAutoPlay();
            }
        },

        nextSlide() {
            const nextIndex = (this.currentSlide + 1) % this.totalSlides;
            this.setActiveSlide(nextIndex);
        },

        prevSlide() {
            const prevIndex = (this.currentSlide - 1 + this.totalSlides) % this.totalSlides;
            this.setActiveSlide(prevIndex);
        },

        pauseAutoPlay() {
            this.isPaused = true;
            this.stopAnimation();
        },

        resumeAutoPlay() {
            if (this.isPaused) {
                // Пересчитываем время начала с учетом паузы
                const currentFill = this.strips[this.currentSlide].querySelector('.strip-fill');
                if (currentFill) {
                    const currentWidth = parseFloat(currentFill.style.width) || 0;
                    const progress = currentWidth / 100;
                    const elapsed = progress * this.slideDuration;

                    this.animationStartTime = Date.now() - elapsed;
                }

                this.isPaused = false;
                this.animateStripFill();
            }
        }
    };

    // Инициализируем карусель только если она есть на странице
    if (carousel.slides.length > 0 && carousel.strips.length > 0) {
        carousel.init();

        // Пауза при наведении на прогресс-бар
        const progressContainer = document.querySelector('.carousel-progress-container');
        if (progressContainer) {
            progressContainer.addEventListener('mouseenter', () => {
                carousel.pauseAutoPlay();
            });

            progressContainer.addEventListener('mouseleave', () => {
                carousel.resumeAutoPlay();
            });
        }
    } else {
        console.log('ℹ️ Главная карусель на этой странице отсутствует — пропускаем инициализацию');
    }

    // ============ КАРУСЕЛЬ ПРЕПОДАВАТЕЛЕЙ ============
    console.log('👨‍🏫 Инициализация карусели преподавателей');

    const teachersCarousel = {
        carousel: document.querySelector('.teachers-carousel'),
        track: document.querySelector('.teachers-track'),
        cards: document.querySelectorAll('.teacher-card'),
        prevBtn: document.querySelector('.teachers-prev'),
        nextBtn: document.querySelector('.teachers-next'),

        currentIndex: 0,
        totalCards: 6,
        visibleCards: 2,
        gap: 30,
        cardWidth: 0,
        containerWidth: 0,

        isDragging: false,
        startPosX: 0,
        currentTranslate: 0,
        prevTranslate: 0,
        animationID: null,

        init() {
            if (!this.carousel || !this.track || !this.prevBtn || !this.nextBtn || this.cards.length === 0) {
                console.log('ℹ️ Блок карусели преподавателей на этой странице отсутствует — пропускаем инициализацию');
                return;
            }

            this.totalCards = this.cards.length;

            this.updateContainerWidth();
            this.calculateCardWidth();
            this.updateCarousel();

            // Кнопки навигации
            this.prevBtn.addEventListener('click', () => {
                this.prevSlide();
            });

            this.nextBtn.addEventListener('click', () => {
                this.nextSlide();
            });

            // События для drag & drop
            this.setupDragEvents();

            // Адаптивность при изменении размера окна
            window.addEventListener('resize', () => {
                this.updateContainerWidth();
                this.calculateCardWidth();
                this.updateCarousel();
            });
        },

        updateContainerWidth() {
            this.containerWidth = this.carousel.offsetWidth;
        },

        calculateCardWidth() {
            const totalGap = (this.visibleCards - 1) * this.gap;
            this.cardWidth = (this.containerWidth - totalGap) / this.visibleCards;
            // На мобильных - 1 карточка
            if (window.innerWidth < 768) {
                this.visibleCards = 1;
                this.cardWidth = this.containerWidth;
            } else {
                this.visibleCards = 2;
            }
        },

        updateCarousel() {
            // Ограничиваем currentIndex
            const maxIndex = Math.max(0, this.totalCards - this.visibleCards);
            this.currentIndex = Math.min(this.currentIndex, maxIndex);
            // Рассчитываем точный сдвиг для идеального попадания
            const translateX = -this.currentIndex * (this.cardWidth + this.gap);
            this.track.style.transform = `translateX(${translateX}px)`;
            this.currentTranslate = translateX;
            this.prevTranslate = translateX;
        },

        nextSlide() {
            const maxIndex = Math.max(0, this.totalCards - this.visibleCards);
            if (this.currentIndex < maxIndex) {
                this.currentIndex += this.visibleCards;
                this.updateCarousel();
            }
        },

        prevSlide() {
            if (this.currentIndex > 0) {
                this.currentIndex -= this.visibleCards;
                this.currentIndex = Math.max(this.currentIndex, 0);
                this.updateCarousel();
            }
        },

        setupDragEvents() {
            // События мыши
            this.carousel.addEventListener('mousedown', (e) => {
                this.dragStart(e.clientX);
            });
            this.carousel.addEventListener('touchstart', (e) => {
                this.dragStart(e.touches[0].clientX);
            });
            document.addEventListener('mousemove', (e) => {
                this.dragMove(e.clientX);
            });
            document.addEventListener('touchmove', (e) => {
                this.dragMove(e.touches[0].clientX);
            });
            document.addEventListener('mouseup', () => {
                this.dragEnd();
            });
            document.addEventListener('touchend', () => {
                this.dragEnd();
            });
            // Предотвращаем выделение текста при перетаскивании
            this.carousel.addEventListener('dragstart', (e) => {
                e.preventDefault();
            });
        },

        dragStart(posX) {
            this.isDragging = true;
            this.startPosX = posX;
            this.animationID = requestAnimationFrame(this.animation.bind(this));
            this.carousel.style.cursor = 'grabbing';
            this.track.style.transition = 'none';
        },

        dragMove(posX) {
            if (!this.isDragging) return;
            const currentX = posX;
            const diffX = currentX - this.startPosX;
            // Ограничиваем перемещение
            const totalWidth = this.totalCards * (this.cardWidth + this.gap) - this.gap;
            const maxTranslate = Math.max(0, totalWidth - this.containerWidth);
            let newTranslate = this.prevTranslate + diffX;
            if (newTranslate > 0) {
                newTranslate = 0;
            } else if (newTranslate < -maxTranslate) {
                newTranslate = -maxTranslate;
            }
            this.currentTranslate = newTranslate;
        },

        dragEnd() {
            if (!this.isDragging) return;
            this.isDragging = false;
            cancelAnimationFrame(this.animationID);
            this.carousel.style.cursor = 'grab';
            this.track.style.transition = 'transform 0.3s ease';
            // Определяем ближайшую группу из 2 карточек для идеального попадания
            const movedBy = this.currentTranslate - this.prevTranslate;
            const threshold = this.cardWidth * 0.4;
            if (Math.abs(movedBy) > threshold) {
                // Вычисляем сколько карточек пролистали
                const cardsMoved = Math.round(Math.abs(movedBy) / (this.cardWidth + this.gap));
                if (movedBy < 0) {
                    // Двигаем вправо (вперед)
                    this.currentIndex = Math.min(
                        this.currentIndex + cardsMoved,
                        Math.max(0, this.totalCards - this.visibleCards)
                    );
                } else if (movedBy > 0) {
                    // Двигаем влево (назад)
                    this.currentIndex = Math.max(this.currentIndex - cardsMoved, 0);
                }
                // Выравниваем по группам из 2 карточек
                if (this.visibleCards === 2) {
                    this.currentIndex = Math.floor(this.currentIndex / 2) * 2;
                }
            }
            // Обновляем позицию с анимацией
            this.updateCarousel();
            this.prevTranslate = this.currentTranslate;
        },

        animation() {
            if (!this.isDragging) return;
            this.track.style.transform = `translateX(${this.currentTranslate}px)`;
            this.animationID = requestAnimationFrame(this.animation.bind(this));
        }
    };

    // Инициализируем карусель преподавателей
    teachersCarousel.init();

    // ============ ОБНОВЛЯЕМ АВАТАРКИ ============
    // Вызываем сразу после загрузки
    setTimeout(updateAvatarInitials, 100);

    // И через 1 секунду на всякий случай
    setTimeout(updateAvatarInitials, 1000);

    // ============ ПЕРЕКЛЮЧЕНИЕ ТЕМЫ ============
    console.log('🎨 Инициализация темы');

    const themeBtn = document.getElementById('theme-toggle');
    const themeText = document.getElementById('theme-toggle-text');
    const siteLogo = document.getElementById('site-logo');
    const themeVideo = document.getElementById('theme-video');

    function updateSiteLogo(theme) {
        if (!siteLogo) return;

        const darkLogo = siteLogo.dataset.logoDark;
        const lightLogo = siteLogo.dataset.logoLight;

        if (theme === 'light' && lightLogo) {
            siteLogo.src = darkLogo;
        } else if (theme === 'dark' && darkLogo) {
            siteLogo.src = lightLogo;
        }
    }

    // НОВАЯ ФУНКЦИЯ: СМЕНА ВИДЕО ПРИ ПЕРЕКЛЮЧЕНИИ ТЕМЫ
    // НОВАЯ ФУНКЦИЯ: СМЕНА ВИДЕО ПРИ ПЕРЕКЛЮЧЕНИИ ТЕМЫ
function updateThemeVideo(theme) {
    const videoContainer = document.querySelector('.asp-aqua-video');
    if (!videoContainer) return;

    const oldVideo = document.getElementById('theme-video');
    if (!oldVideo) return;

    const videoSrcDark = oldVideo.dataset.videoDark;
    const videoSrcLight = oldVideo.dataset.videoLight;

    let newSrc = null;
    if (theme === 'dark' && videoSrcDark) {
        newSrc = videoSrcDark;
    } else if (theme === 'light' && videoSrcLight) {
        newSrc = videoSrcLight;
    }

    if (!newSrc) return;

    // Сохраняем текущее время воспроизведения
    const currentTime = oldVideo.currentTime;
    const isPaused = oldVideo.paused;

    // Создаём новый элемент video
    const newVideo = document.createElement('video');
    newVideo.id = 'theme-video';
    newVideo.autoplay = true;
    newVideo.muted = true;
    newVideo.loop = true;
    newVideo.setAttribute('data-video-dark', videoSrcDark);
    newVideo.setAttribute('data-video-light', videoSrcLight);

    // Создаём source элемент
    const source = document.createElement('source');
    source.src = newSrc;
    source.type = 'video/mp4';
    newVideo.appendChild(source);

    // Добавляем текст для неподдерживаемых браузеров
    newVideo.appendChild(document.createTextNode('Ваш браузер не поддерживает видео тег.'));

    // Заменяем старое видео новым
    oldVideo.replaceWith(newVideo);

    // Восстанавливаем позицию воспроизведения
    newVideo.addEventListener('loadeddata', function onLoaded() {
        newVideo.currentTime = currentTime;
        if (!isPaused) newVideo.play();
        newVideo.removeEventListener('loadeddata', onLoaded);
    });

    console.log('🎬 Видео переключено на тему:', theme);
}

    function setTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('theme', theme);

        updateSiteLogo(theme);
        updateThemeVideo(theme);  // <-- ДОБАВЛЕН ВЫЗОВ

        if (themeText) {
            themeText.textContent = theme === 'light' ? 'Светлая' : 'Тёмная';
        }

        if (themeBtn) {
            themeBtn.setAttribute('aria-pressed', theme === 'light' ? 'true' : 'false');
        }

        console.log('🎨 Тема установлена:', theme);
    }

    const savedTheme =
        localStorage.getItem('theme') ||
        document.documentElement.getAttribute('data-theme') ||
        'dark';

    setTheme(savedTheme);

    if (themeBtn) {
        themeBtn.addEventListener('click', function (e) {
            e.preventDefault();
            e.stopPropagation();

            const currentTheme = document.documentElement.getAttribute('data-theme') || 'dark';
            const nextTheme = currentTheme === 'light' ? 'dark' : 'light';

            setTheme(nextTheme);
        });
    }

    console.log('✅ Все скрипты инициализированы');
});