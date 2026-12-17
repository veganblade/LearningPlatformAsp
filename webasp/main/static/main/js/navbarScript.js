// navbarScript.js – управление уведомлениями и профилем
document.addEventListener('DOMContentLoaded', function() {
    const notificationWrapper = document.getElementById('notification-wrapper');
    const notificationDropdown = document.getElementById('notification-dropdown');
    const notificationList = document.getElementById('notification-list');
    const badge = document.getElementById('notification-badge');
    const markAllBtn = document.getElementById('mark-all-read');

    const profileWrapper = document.querySelector('.user-profile-wrapper');
    const userDropdown = document.querySelector('.user-dropdown-menu');

    if (!notificationWrapper) return;

    let notifTimeout = null;
    let profileTimeout = null;

    // === ЧТЕНИЕ PREVUNREAD ИЗ SESSIONSTORAGE (чтобы переживать перезагрузки) ===
    let prevUnread = parseInt(sessionStorage.getItem('prevUnread') || '0', 10);
    let isFirstLoadInSession = !sessionStorage.getItem('prevUnreadInitialized');
    let lastSoundTime = parseInt(sessionStorage.getItem('lastSoundTime') || '0', 10);

    // === ВСПОМОГАТЕЛЬНЫЕ ===
    function getCsrfToken() {
        const names = ['asp_aqua_csrf', 'csrftoken'];
        for (const name of names) {
            const match = document.cookie.match(new RegExp('(^|;\\s*)' + name + '=([^;]*)'));
            if (match) return decodeURIComponent(match[2]);
        }
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    function getIcon(category) {
        const map = { 'news':'📰', 'course':'📚', 'profile':'👤', 'material':'📁', 'system':'⚙️', 'quiz':'📝' };
        return map[category] || '🔔';
    }

    // === ЗАГРУЗКА УВЕДОМЛЕНИЙ ===
function loadNotifications(callback) {
    fetch('/api/notifications/')
        .then(r => r.json())
        .then(data => {
            const show = data.notifications.slice(0, 10);
            if (show.length === 0) {
                notificationList.innerHTML = '<div class="notification-empty">Нет уведомлений</div>';
            } else {
                notificationList.innerHTML = show.map(n => `
                    <div class="notification-item ${n.is_read ? '' : 'unread'}"
                         data-id="${n.id}"
                         data-link="${n.link || ''}"
                         role="button"
                         tabindex="0">
                        <span class="notif-icon">${getIcon(n.category)}</span>
                        <div class="notif-body">
                            <div class="notif-title">${n.title}</div>
                            <div class="notif-message">${n.message}</div>
                            <div class="notif-time">${n.created_at}</div>
                        </div>
                    </div>
                `).join('');

                // Обработчик клика по уведомлению — переход по ссылке
                notificationList.querySelectorAll('.notification-item').forEach(item => {
                    const link = item.dataset.link;
                    if (!link) return;

                    const goToLink = function(e) {
                        // Если клик по кнопке внутри — не переходим (на будущее)
                        if (e && e.target.closest('button')) return;
                        window.location.href = link;
                    };

                    item.addEventListener('click', goToLink);
                    item.addEventListener('keydown', function(e) {
                        if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            goToLink(e);
                        }
                    });
                });
            }
            if (callback) callback();
        })
        .catch(() => {
            notificationList.innerHTML = '<div class="notification-empty">Ошибка загрузки</div>';
        });
}

    // === ОБНОВЛЕНИЕ БЕЙДЖА ===
    function updateBadge() {
        fetch('/api/notifications/')
            .then(r => r.json())
            .then(data => {
                const unread = data.notifications.filter(n => !n.is_read).length;

                // Обновляем бейдж
                if (unread > 0) {
                    badge.textContent = unread > 99 ? '99+' : unread;
                    badge.style.display = 'inline-block';
                } else {
                    badge.style.display = 'none';
                }

                // === ЗВУК ===
                // Играем ТОЛЬКО если:
                // 1) Это не первая загрузка страницы в текущей сессии браузера
                // 2) Количество непрочитанных реально выросло
                // 3) С последнего звука прошло больше 5 секунд (защита от спама)
                const now = Date.now();
                if (!isFirstLoadInSession && unread > prevUnread && (now - lastSoundTime > 5000)) {
                    const hasGlobal = data.notifications.some(n => !n.is_read && n.type === 'global');
                    if (hasGlobal) {
                        new Audio('/static/main/sounds/notification.mp3').play().catch(e => {});
                        lastSoundTime = now;
                        sessionStorage.setItem('lastSoundTime', now);
                    }
                }

                // Обновляем prevUnread и сохраняем в sessionStorage
                prevUnread = unread;
                sessionStorage.setItem('prevUnread', unread);
                sessionStorage.setItem('prevUnreadInitialized', '1');
                isFirstLoadInSession = false;
            })
            .catch(e => console.error('Ошибка обновления бейджа:', e));
    }

    // === АВТО-ПОМЕТКА ПРОЧИТАННЫМИ ===
    function markAllAsRead() {
        return fetch('/api/notifications/read-all/', {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'X-Requested-With': 'XMLHttpRequest',
            },
            credentials: 'same-origin',
        })
        .then(r => {
            if (!r.ok) throw new Error('HTTP ' + r.status);
            return r.json();
        })
        .then(data => {
            badge.textContent = '';
            badge.style.display = 'none';
            prevUnread = 0;
            sessionStorage.setItem('prevUnread', '0');
            return data;
        })
        .catch(e => console.error('Ошибка пометки прочитанными:', e));
    }

    // === ОТКРЫТИЕ/ЗАКРЫТИЕ ПАНЕЛЕЙ ===
    function openNotifications() {
        clearTimeout(notifTimeout);
        clearTimeout(profileTimeout);

        if (userDropdown) {
            userDropdown.style.display = 'none';
            userDropdown.classList.remove('open');
        }
        if (profileWrapper) {
            profileWrapper.classList.remove('active');
        }

        notificationDropdown.classList.add('open');

        loadNotifications(() => {
            setTimeout(() => {
                markAllAsRead().then(() => {
                    notificationList.querySelectorAll('.notification-item.unread').forEach(el => {
                        el.classList.remove('unread');
                    });
                });
            }, 800);
        });
    }

    function closeNotifications() {
        clearTimeout(notifTimeout);
        notifTimeout = setTimeout(() => {
            if (!notificationWrapper.matches(':hover') && !notificationDropdown.matches(':hover')) {
                notificationDropdown.classList.remove('open');
                if (userDropdown) {
                    userDropdown.style.display = '';
                }
            }
        }, 300);
    }

    function openProfile() {
        clearTimeout(notifTimeout);
        clearTimeout(profileTimeout);
        notificationDropdown.classList.remove('open');
        if (userDropdown) {
            userDropdown.style.display = '';
            userDropdown.classList.add('open');
        }
        if (profileWrapper) {
            profileWrapper.classList.add('active');
        }
    }

    function closeProfile() {
        clearTimeout(profileTimeout);
        profileTimeout = setTimeout(() => {
            if (profileWrapper && !profileWrapper.matches(':hover') && userDropdown && !userDropdown.matches(':hover')) {
                userDropdown.classList.remove('open');
                profileWrapper.classList.remove('active');
            }
        }, 300);
    }

    // === НАВЕДЕНИЕ НА КОЛОКОЛЬЧИК ===
    notificationWrapper.addEventListener('mouseenter', openNotifications);
    notificationWrapper.addEventListener('mouseleave', closeNotifications);
    notificationDropdown.addEventListener('mouseenter', () => clearTimeout(notifTimeout));
    notificationDropdown.addEventListener('mouseleave', closeNotifications);

    // === НАВЕДЕНИЕ НА ПРОФИЛЬ ===
    if (profileWrapper && userDropdown) {
        profileWrapper.addEventListener('mouseenter', openProfile);
        profileWrapper.addEventListener('mouseleave', closeProfile);
        userDropdown.addEventListener('mouseenter', () => clearTimeout(profileTimeout));
        userDropdown.addEventListener('mouseleave', closeProfile);
    }

    // === КНОПКА "ВСЕ ПРОЧИТАНЫ" ===
    if (markAllBtn) {
        markAllBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            markAllAsRead().then(() => {
                notificationList.querySelectorAll('.notification-item.unread').forEach(el => {
                    el.classList.remove('unread');
                });
            });
        });
    }

    // === ИНИЦИАЛИЗАЦИЯ ===
    updateBadge();
    setInterval(updateBadge, 30000);

    // === ЗАКРЫТИЕ ПРИ КЛИКЕ ВНЕ ===
    document.addEventListener('click', function(e) {
        if (!e.target.closest('.notification-wrapper') && !e.target.closest('.user-profile-wrapper')) {
            notificationDropdown.classList.remove('open');
            if (userDropdown) {
                userDropdown.classList.remove('open');
                userDropdown.style.display = '';
            }
            if (profileWrapper) {
                profileWrapper.classList.remove('active');
            }
        }
    });
});