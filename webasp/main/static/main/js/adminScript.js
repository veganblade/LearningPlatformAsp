// adminScript.js

function updateStatuses() {
    // Получаем все строки таблицы с пользователями
    const rows = document.querySelectorAll('.admin-users-table tbody tr');
    rows.forEach(row => {
        const userId = row.dataset.userId;
        const lastActivityTimestamp = parseFloat(row.dataset.lastActivity);
        if (!lastActivityTimestamp) return;

        const now = Date.now() / 1000; // текущее время в секундах
        const diff = now - lastActivityTimestamp;
        const isOnline = diff < 300; // 5 минут

        const statusEl = document.getElementById('status-' + userId);
        const activityEl = document.getElementById('activity-' + userId);
        if (!statusEl || !activityEl) return;

        // Обновляем статус
        if (isOnline) {
            statusEl.className = 'online-status online';
            statusEl.innerHTML = '<span class="status-dot"></span> Онлайн';
        } else {
            statusEl.className = 'online-status offline';
            statusEl.innerHTML = '<span class="status-dot"></span> Офлайн';
        }

        // Обновляем время (если нужно, можно вывести относительное)
        // Для простоты оставим как есть, но можно обновить через AJAX
    });
}

// Обновлять статусы каждые 30 секунд
setInterval(updateStatuses, 30000);

// Также обновляем при загрузке страницы
document.addEventListener('DOMContentLoaded', updateStatuses);