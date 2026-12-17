// profileScript.js – финальная версия с обновлением аватарки в навбаре

// ============ ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ ============
let _initialFormValues = {};
let _initialPhotoUrl = null;
let _initialPhotoExists = false;

// ============ ОСНОВНЫЕ ФУНКЦИИ ============

function initActiveCoursesSlider() {
    const prevBtn = document.getElementById('activeCoursePrev');
    const nextBtn = document.getElementById('activeCourseNext');
    const titleElement = document.getElementById('activeCourseTitle');
    const slides = document.querySelectorAll('.active-course-slide');

    if (!slides.length) return;
    if (!prevBtn || !nextBtn || !titleElement) return;

    let currentIndex = 0;
    let isAnimating = false;
    const animationDuration = 520;

    function restartAnimation(element, className) {
        if (!element) return;
        element.classList.remove('is-animating-next', 'is-animating-prev');
        void element.offsetWidth;
        element.classList.add(className);
    }

    function clearAnimationClasses() {
        slides.forEach(slide => slide.classList.remove('is-animating-next', 'is-animating-prev'));
        titleElement.classList.remove('is-animating-next', 'is-animating-prev');
    }

    function updateButtons() {
        const hasMultipleSlides = slides.length > 1;
        prevBtn.disabled = !hasMultipleSlides || isAnimating;
        nextBtn.disabled = !hasMultipleSlides || isAnimating;
    }

    function updateSlider(direction = 'next', isInitial = false) {
        slides.forEach((slide, index) => slide.classList.toggle('is-active', index === currentIndex));
        const currentTitle = slides[currentIndex].dataset.courseTitle || '';
        titleElement.textContent = currentTitle;

        if (!isInitial) {
            const animationClass = direction === 'prev' ? 'is-animating-prev' : 'is-animating-next';
            restartAnimation(slides[currentIndex], animationClass);
            restartAnimation(titleElement, animationClass);
            setTimeout(() => {
                clearAnimationClasses();
                isAnimating = false;
                updateButtons();
            }, animationDuration);
        }
        updateButtons();
    }

    function changeSlide(direction) {
        if (isAnimating) return;
        isAnimating = true;
        updateButtons();
        currentIndex = direction === 'prev'
            ? (currentIndex - 1 + slides.length) % slides.length
            : (currentIndex + 1) % slides.length;
        updateSlider(direction, false);
    }

    prevBtn.addEventListener('click', () => changeSlide('prev'));
    nextBtn.addEventListener('click', () => changeSlide('next'));
    updateSlider('next', true);
}

function initCopyToClipboard() {
    const copyCards = document.querySelectorAll('.profile-info-card[data-copy]');
    if (!copyCards.length) return;

    let toast = document.querySelector('.copy-toast');
    if (!toast) {
        toast = document.createElement('div');
        toast.className = 'copy-toast';
        document.body.appendChild(toast);
    }

    let toastTimeout;

    function showCopyToast(text) {
        toast.textContent = text;
        toast.classList.add('show');
        clearTimeout(toastTimeout);
        toastTimeout = setTimeout(() => toast.classList.remove('show'), 2000);
    }

    copyCards.forEach(card => {
        card.addEventListener('click', function(e) {
            if (e.target.closest('.edit-btn') || e.target.closest('button')) return;

            const textToCopy = this.dataset.copy;
            const copyIcon = this.querySelector('.copy-icon');

            if (copyIcon) {
                copyIcon.textContent = '✅';
                copyIcon.classList.add('copied');
                setTimeout(() => {
                    copyIcon.textContent = '📋';
                    copyIcon.classList.remove('copied');
                }, 1000);
            }

            if (navigator.clipboard?.writeText) {
                navigator.clipboard.writeText(textToCopy)
                    .then(() => showCopyToast('✅ Скопировано: ' + textToCopy))
                    .catch(() => fallbackCopy(textToCopy));
            } else {
                fallbackCopy(textToCopy);
            }
        });
    });

    function fallbackCopy(text) {
        const textarea = document.createElement('textarea');
        textarea.value = text;
        textarea.style.position = 'fixed';
        textarea.style.opacity = '0';
        document.body.appendChild(textarea);
        textarea.select();
        try {
            document.execCommand('copy');
            showCopyToast('✅ Скопировано: ' + text);
        } catch {
            showCopyToast('❌ Не удалось скопировать');
        }
        document.body.removeChild(textarea);
    }
}

// ============ МОДАЛЬНОЕ ОКНО ============

function openCustomModal() {
    const modal = document.getElementById('customEditModal');
    if (!modal) return;

    // Восстанавливаем все текстовые поля формы из сохранённых начальных значений
    const form = document.getElementById('profileEditForm');
    if (form && _initialFormValues) {
        for (const [name, value] of Object.entries(_initialFormValues)) {
            const input = form.querySelector(`[name="${name}"]`);
            if (input) {
                if (input.tagName === 'SELECT') {
                    input.value = value;
                } else {
                    input.value = value;
                }
            }
        }
    }

    // Восстанавливаем фото
    const previewImg = document.getElementById('avatarPreviewImg');
    const placeholder = document.getElementById('avatarPlaceholder');
    const deleteBtn = document.getElementById('avatarDeleteBtn');
    const deleteInput = document.getElementById('delete-photo-input');
    const fileInput = document.getElementById('id_photo');

    if (previewImg && placeholder && deleteBtn) {
        if (_initialPhotoExists && _initialPhotoUrl) {
            previewImg.src = _initialPhotoUrl;
            previewImg.style.display = 'block';
            placeholder.style.display = 'none';
            deleteBtn.style.display = 'flex';
        } else {
            previewImg.style.display = 'none';
            previewImg.src = '';
            placeholder.style.display = 'flex';
            deleteBtn.style.display = 'none';
        }
    }

    if (deleteInput) deleteInput.value = '';
    if (fileInput) fileInput.value = '';

    modal.style.display = 'flex';
    document.body.style.overflow = 'hidden';
    setTimeout(() => modal.style.opacity = '1', 10);
}

function closeCustomModal() {
    const modal = document.getElementById('customEditModal');
    if (!modal) return;

    // Восстанавливаем исходное состояние фото (если не было сохранения)
    const previewImg = document.getElementById('avatarPreviewImg');
    const placeholder = document.getElementById('avatarPlaceholder');
    const deleteBtn = document.getElementById('avatarDeleteBtn');
    const deleteInput = document.getElementById('delete-photo-input');
    const fileInput = document.getElementById('id_photo');

    if (previewImg && placeholder && deleteBtn) {
        if (_initialPhotoExists && _initialPhotoUrl) {
            previewImg.src = _initialPhotoUrl;
            previewImg.style.display = 'block';
            placeholder.style.display = 'none';
            deleteBtn.style.display = 'flex';
        } else {
            previewImg.style.display = 'none';
            previewImg.src = '';
            placeholder.style.display = 'flex';
            deleteBtn.style.display = 'none';
        }
    }

    if (deleteInput) deleteInput.value = '';
    if (fileInput) fileInput.value = '';

    modal.style.opacity = '0';
    modal.style.backdropFilter = 'blur(0px)';
    setTimeout(() => {
        modal.style.display = 'none';
        document.body.style.overflow = '';
    }, 400);
}

// ============ УВЕДОМЛЕНИЯ ============

function showSuccessToast(message) {
    document.querySelectorAll('.success-toast').forEach(t => t.remove());
    const toast = document.createElement('div');
    toast.className = 'success-toast';
    toast.innerHTML = `<span style="margin-right:10px;font-size:1.2rem;">✅</span><span style="flex:1;">${message}</span><button onclick="this.parentElement.remove()" style="background:none;border:none;color:white;font-size:1.5rem;margin-left:15px;cursor:pointer;line-height:1;padding:0;width:24px;height:24px;display:flex;align-items:center;justify-content:center;">×</button>`;
    Object.assign(toast.style, {
        position:'fixed', top:'20px', right:'20px',
        background:'#28a745', color:'white', padding:'15px 20px',
        borderRadius:'8px', boxShadow:'0 5px 15px rgba(40,167,69,0.3)',
        zIndex:'10001', display:'flex', alignItems:'center',
        animation:'slideInRight 0.3s ease', fontWeight:'500',
        maxWidth:'400px', minWidth:'300px'
    });
    document.body.appendChild(toast);
    setTimeout(() => {
        if (toast.parentNode) {
            toast.style.animation = 'fadeOut 0.3s ease';
            setTimeout(() => toast.remove(), 300);
        }
    }, 5000);
}

function showErrorToast(message) {
    document.querySelectorAll('.error-toast').forEach(t => t.remove());
    const toast = document.createElement('div');
    toast.className = 'error-toast';
    toast.innerHTML = `<span style="margin-right:10px;font-size:1.2rem;">⚠️</span><span style="flex:1;">${message}</span><button onclick="this.parentElement.remove()" style="background:none;border:none;color:white;font-size:1.5rem;margin-left:15px;cursor:pointer;line-height:1;padding:0;width:24px;height:24px;display:flex;align-items:center;justify-content:center;">×</button>`;
    Object.assign(toast.style, {
        position:'fixed', top:'20px', right:'20px',
        background:'#dc3545', color:'white', padding:'15px 20px',
        borderRadius:'8px', boxShadow:'0 5px 15px rgba(220,53,69,0.3)',
        zIndex:'10001', display:'flex', alignItems:'center',
        animation:'slideInRight 0.3s ease', fontWeight:'500',
        maxWidth:'400px', minWidth:'300px'
    });
    document.body.appendChild(toast);
    setTimeout(() => {
        if (toast.parentNode) {
            toast.style.animation = 'fadeOut 0.3s ease';
            setTimeout(() => toast.remove(), 300);
        }
    }, 5000);
}

function addToastAnimations() {
    const style = document.createElement('style');
    style.textContent = `
        @keyframes slideInRight { from { transform:translateX(100%);opacity:0; } to { transform:translateX(0);opacity:1; } }
        @keyframes fadeOut { from { opacity:1;transform:translateX(0); } to { opacity:0;transform:translateX(20px); } }
        @keyframes buttonSpin { to { transform:rotate(360deg); } }
        .modal-btn-save.loading { position:relative; color:transparent !important; }
        .modal-btn-save.loading::after { content:''; position:absolute; left:50%; top:50%; width:20px; height:20px; margin-left:-10px; margin-top:-10px; border:2px solid white; border-top-color:transparent; border-radius:50%; animation:buttonSpin 0.8s linear infinite; }
        .modal-btn-save.success { background:linear-gradient(135deg,#28a745,#20c997) !important; animation:pulse 0.5s ease 3; }
        @keyframes pulse { 0%,100% { box-shadow:0 6px 20px rgba(40,167,69,0.4); } 50% { box-shadow:0 6px 30px rgba(40,167,69,0.6); } }
    `;
    document.head.appendChild(style);
}

// ============ ОБНОВЛЕНИЕ ДАННЫХ НА СТРАНИЦЕ ============

function updateProfileData(userData) {
    console.log('Обновление данных на странице:', userData);

    // 1. Полное имя
    if (userData.full_name) {
        const nameEl = document.querySelector('.user-fullname');
        if (nameEl) {
            nameEl.textContent = userData.full_name;
            nameEl.style.animation = 'none';
            setTimeout(() => nameEl.style.animation = 'fadeIn 0.5s ease', 10);
        }
    }

    // 2. Инициалы для аватарок
    if (userData.initials) {
        ['avatar-initials-profile', '.user-avatar .avatar-initials', '.user-avatar-large .avatar-initials-large']
            .forEach(sel => {
                const el = document.querySelector(sel);
                if (el) el.textContent = userData.initials;
            });
    }

    // 3. Имя в навбаре
    if (userData.first_name) {
        const navName = document.querySelector('.user-name-in-nav');
        if (navName) navName.textContent = userData.first_name;
    }

    // 4. Полное имя в выпадающем меню
    if (userData.last_name || userData.first_name) {
        const navFull = document.querySelector('.user-dropdown-header .user-full-name');
        if (navFull) {
            navFull.textContent = `${userData.last_name || ''} ${userData.first_name || ''}`.trim() || 'Пользователь';
        }
    }

    // 5. Должность сверху
    if (userData.position !== undefined) {
        const role = document.querySelector('.user-role-brief');
        if (role) role.textContent = userData.position || 'Должность не указана';
    }

    // 6. Контактные карточки
    ['Отдел', 'Город', 'Дата рождения', 'Пол', 'Телефон', 'Электронная почта'].forEach(label => {
        const keyMap = {
            'Отдел': 'department', 'Город': 'city', 'Дата рождения': 'birth_date',
            'Пол': 'gender', 'Телефон': 'phone', 'Электронная почта': 'email'
        };
        const val = userData[keyMap[label]];
        if (val !== undefined) updateContactCard(label, val);
    });

    // 7. Обновляем аватарку в профиле (основная)
    const avatarContainer = document.querySelector('.avatar-circle-large');
    if (avatarContainer) {
        if (userData.photo_url) {
            avatarContainer.innerHTML = `<img src="${userData.photo_url}" alt="Аватар" class="avatar-image">`;
        } else {
            const initials = userData.initials || '??';
            avatarContainer.innerHTML = `<span class="avatar-initials-profile">${initials}</span>`;
        }
    }

    // 8. Обновляем аватарку в модалке (кликабельную) и обновляем исходное состояние
    const previewImg = document.getElementById('avatarPreviewImg');
    const placeholder = document.getElementById('avatarPlaceholder');
    const deleteBtn = document.getElementById('avatarDeleteBtn');
    if (previewImg && placeholder && deleteBtn) {
        if (userData.photo_url) {
            previewImg.src = userData.photo_url;
            previewImg.style.display = 'block';
            placeholder.style.display = 'none';
            deleteBtn.style.display = 'flex';
            _initialPhotoUrl = userData.photo_url;
            _initialPhotoExists = true;
        } else {
            previewImg.style.display = 'none';
            previewImg.src = '';
            placeholder.style.display = 'flex';
            deleteBtn.style.display = 'none';
            _initialPhotoUrl = null;
            _initialPhotoExists = false;
        }
    }

    // 9. ОБНОВЛЯЕМ АВАТАРКУ В НАВБАРЕ (МАЛЕНЬКАЯ)
    const navAvatar = document.querySelector('.user-avatar');
    if (navAvatar) {
        if (userData.photo_url) {
            navAvatar.innerHTML = `<img src="${userData.photo_url}" alt="Аватар" class="avatar-image-small">`;
        } else {
            navAvatar.innerHTML = `<div class="avatar-initials">${userData.initials || '??'}</div>`;
        }
    }

    // 10. ОБНОВЛЯЕМ АВАТАРКУ В ВЫПАДАЮЩЕМ МЕНЮ (БОЛЬШАЯ)
    const navAvatarLarge = document.querySelector('.user-avatar-large');
    if (navAvatarLarge) {
        if (userData.photo_url) {
            navAvatarLarge.innerHTML = `<img src="${userData.photo_url}" alt="Аватар" class="avatar-image-large">`;
        } else {
            navAvatarLarge.innerHTML = `<div class="avatar-initials-large">${userData.initials || '??'}</div>`;
        }
    }

    // 11. Обновляем начальные значения формы после успешного сохранения
    const form = document.getElementById('profileEditForm');
    if (form) {
        const fields = ['first_name', 'last_name', 'email', 'phone', 'department', 'position', 'city', 'birth_date', 'gender'];
        for (const name of fields) {
            const input = form.querySelector(`[name="${name}"]`);
            if (input) {
                if (userData[name] !== undefined) {
                    _initialFormValues[name] = userData[name];
                } else {
                    _initialFormValues[name] = input.value;
                }
            }
        }
    }

    // Сбрасываем скрытые поля после сохранения
    const deleteInput = document.getElementById('delete-photo-input');
    if (deleteInput) deleteInput.value = '';
    const fileInput = document.getElementById('id_photo');
    if (fileInput) fileInput.value = '';

    console.log('Данные на странице обновлены');
}

function updateContactCard(label, newValue) {
    if (newValue === undefined || newValue === null) return;
    document.querySelectorAll('.profile-info-card').forEach(card => {
        const labelEl = card.querySelector('.contact-label');
        if (labelEl && labelEl.textContent.trim() === label) {
            const valueEl = card.querySelector('.contact-value');
            if (valueEl) {
                if (label === 'Дата рождения' && newValue && !isNaN(new Date(newValue))) {
                    const d = new Date(newValue);
                    if (!isNaN(d)) {
                        valueEl.textContent = d.toLocaleDateString('ru-RU');
                        card.dataset.copy = valueEl.textContent;
                        return;
                    }
                }
                valueEl.textContent = newValue || 'Не указан(а)';
                card.dataset.copy = newValue || 'Не указан(а)';
            }
        }
    });
}

function addUpdateAnimations() {
    const style = document.createElement('style');
    style.textContent = `
        @keyframes fadeIn { from { opacity:0;transform:translateY(-5px); } to { opacity:1;transform:translateY(0); } }
        @keyframes rotateCoin { 0% { transform:rotateY(0deg); } 100% { transform:rotateY(360deg); } }
    `;
    document.head.appendChild(style);
}

// ============ ОБРАБОТКА ФОРМЫ РЕДАКТИРОВАНИЯ ============

function initProfileEdit() {
    const form = document.getElementById('profileEditForm');
    if (!form) return;

    // Сохраняем начальные значения всех полей
    const fields = ['first_name', 'last_name', 'email', 'phone', 'department', 'position', 'city', 'birth_date', 'gender'];
    for (const name of fields) {
        const input = form.querySelector(`[name="${name}"]`);
        if (input) {
            _initialFormValues[name] = input.value;
        }
    }

    // Сохраняем начальное состояние фото
    const previewImg = document.getElementById('avatarPreviewImg');
    if (previewImg && previewImg.style.display !== 'none' && previewImg.src) {
        _initialPhotoUrl = previewImg.src;
        _initialPhotoExists = true;
    } else {
        _initialPhotoUrl = null;
        _initialPhotoExists = false;
    }

    // Удаляем старый обработчик, если был
    form.removeEventListener('submit', handleFormSubmit);
    form.addEventListener('submit', handleFormSubmit);
}

async function handleFormSubmit(e) {
    e.preventDefault();
    console.log('Отправка формы...');
    const form = e.target;
    const saveBtn = document.querySelector('.modal-btn-save');

    if (saveBtn) {
        saveBtn.classList.add('loading');
        saveBtn.disabled = true;
    }

    try {
        const formData = new FormData(form);
        const csrf = document.querySelector('[name="csrfmiddlewaretoken"]');
        if (!csrf) {
            showErrorToast('Ошибка безопасности: CSRF токен не найден');
            if (saveBtn) {
                saveBtn.classList.remove('loading');
                saveBtn.disabled = false;
            }
            return;
        }

        const resp = await fetch(form.action, {
            method: 'POST',
            body: formData,
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRFToken': csrf.value
            },
            credentials: 'same-origin'
        });

        if (!resp.ok) throw new Error(`HTTP ошибка! Статус: ${resp.status}`);

        const data = await resp.json();

        if (saveBtn) {
            saveBtn.classList.remove('loading');
            saveBtn.disabled = false;
        }

        if (data.success) {
            if (saveBtn) {
                saveBtn.classList.add('success');
                saveBtn.innerHTML = '<span>✓</span> Успешно сохранено!';
            }
            setTimeout(closeCustomModal, 500);
            showSuccessToast(data.message || 'Данные профиля успешно обновлены!');

            if (data.user_data) {
                updateProfileData(data.user_data);
            } else {
                // fallback – читаем из формы
                const get = (name) => form.querySelector(`[name="${name}"]`)?.value || '';
                const initials = (get('last_name')[0] || '') + (get('first_name')[0] || '');
                updateProfileData({
                    full_name: `${get('last_name')} ${get('first_name')}`.trim(),
                    initials: initials || '??',
                    email: get('email'),
                    phone: get('phone'),
                    department: get('department'),
                    position: get('position'),
                    city: get('city'),
                    birth_date: get('birth_date'),
                    gender: get('gender'),
                    photo_url: null,
                });
            }

            setTimeout(() => {
                if (saveBtn) {
                    saveBtn.classList.remove('success');
                    saveBtn.innerHTML = '<span>✓</span> Сохранить изменения';
                }
            }, 2000);
        } else {
            const err = data.errors ? (Array.isArray(data.errors) ? data.errors.join(', ') : data.errors) : 'Ошибка';
            showErrorToast(err);
        }
    } catch (err) {
        console.error(err);
        if (saveBtn) {
            saveBtn.classList.remove('loading');
            saveBtn.disabled = false;
            saveBtn.innerHTML = '<span>✓</span> Сохранить изменения';
        }
        showErrorToast('Ошибка соединения: ' + err.message);
    }
}

function setupModalHandlers() {
    const editBtn = document.querySelector('.edit-btn');
    if (editBtn) {
        editBtn.addEventListener('click', e => {
            e.preventDefault();
            openCustomModal();
        });
    }
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape') {
            const modal = document.getElementById('customEditModal');
            if (modal && modal.style.display === 'flex') closeCustomModal();
        }
    });
    document.querySelector('.modal-btn-cancel')?.addEventListener('click', closeCustomModal);
    document.querySelector('.edit-modal-close')?.addEventListener('click', closeCustomModal);
}

// ============ ИНИЦИАЛИЗАЦИЯ АВАТАРКИ ============

function initAvatarHandlers() {
    const clickable = document.getElementById('avatarClickable');
    const fileInput = document.getElementById('id_photo');
    const deleteBtn = document.getElementById('avatarDeleteBtn');
    const deleteInput = document.getElementById('delete-photo-input');
    const previewImg = document.getElementById('avatarPreviewImg');
    const placeholder = document.getElementById('avatarPlaceholder');

    if (!clickable || !fileInput) return;

    // Клик по аватарке (кроме крестика) открывает выбор файла
    clickable.addEventListener('click', function(e) {
        if (e.target.closest('#avatarDeleteBtn')) return;
        fileInput.click();
    });

    // Удаление фото через крестик – только интерфейс, форма не отправляется
    if (deleteBtn && deleteInput) {
        deleteBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            deleteInput.value = 'true';
            if (previewImg) {
                previewImg.style.display = 'none';
                previewImg.src = '';
            }
            if (placeholder) placeholder.style.display = 'flex';
            deleteBtn.style.display = 'none';
            fileInput.value = '';
        });
    }

    // При выборе нового файла – обновляем превью и сбрасываем delete_photo
    fileInput.addEventListener('change', function(e) {
        const file = e.target.files[0];
        if (file) {
            if (deleteInput) deleteInput.value = '';
            const reader = new FileReader();
            reader.onload = function(ev) {
                if (previewImg) {
                    previewImg.src = ev.target.result;
                    previewImg.style.display = 'block';
                }
                if (placeholder) placeholder.style.display = 'none';
                if (deleteBtn) deleteBtn.style.display = 'flex';
            };
            reader.readAsDataURL(file);
        }
    });
}

// ============ ГЛАВНАЯ ИНИЦИАЛИЗАЦИЯ ============

document.addEventListener('DOMContentLoaded', function () {
    console.log('=== ЗАГРУЗКА ЛИЧНОГО КАБИНЕТА ===');
    addToastAnimations();
    addUpdateAnimations();
    initActiveCoursesSlider();
    initProfileEdit();
    setupModalHandlers();
    initCopyToClipboard();
    initAvatarHandlers();

    // Автоскрытие сообщений
    setTimeout(() => {
        document.querySelectorAll('.alert').forEach(msg => {
            msg.style.transition = 'opacity 0.5s ease';
            msg.style.opacity = '0';
            setTimeout(() => msg.remove(), 500);
        });
    }, 5000);

    console.log('=== ЛИЧНЫЙ КАБИНЕТ ЗАГРУЖЕН ===');
});