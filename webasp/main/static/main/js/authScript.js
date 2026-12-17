/* СКРИПТ ДЛЯ СТРАНИЦЫ АВТОРИЗАЦИИ - РАБОЧИЙ ВАРИАНТ */
document.addEventListener('DOMContentLoaded', function() {
    console.log('🔐 Страница авторизации загружена');
    
    // 1. Переключение видимости пароля
    const toggleBtn = document.getElementById('togglePassword');
    const passwordInput = document.getElementById('id_password');
    
    if (toggleBtn && passwordInput) {
        toggleBtn.addEventListener('click', function() {
            const type = passwordInput.type === 'password' ? 'text' : 'password';
            passwordInput.type = type;
            this.textContent = type === 'password' ? '👁️' : '🙈';
        });
    }
    
    // 2. "Запомнить меня" - сохранение email
    const rememberCheckbox = document.getElementById('remember');
    const emailInput = document.getElementById('id_username');
    
    if (rememberCheckbox && emailInput) {
        // Восстанавливаем сохраненный email
        const savedEmail = localStorage.getItem('savedEmail');
        if (savedEmail) {
            emailInput.value = savedEmail;
            if (emailInput.value) {
                emailInput.classList.add('has-value');
            }
        }
        
        // Сохраняем email при изменении
        emailInput.addEventListener('input', function() {
            if (rememberCheckbox.checked) {
                localStorage.setItem('savedEmail', this.value);
            }
        });
        
        // Сохраняем настройки чекбокса
        rememberCheckbox.addEventListener('change', function() {
            if (this.checked && emailInput.value) {
                localStorage.setItem('savedEmail', emailInput.value);
            } else {
                localStorage.removeItem('savedEmail');
            }
        });
    }
    
    // 3. Автофокус на поле email если оно пустое
    if (emailInput && !emailInput.value) {
        setTimeout(() => emailInput.focus(), 300);
    }
    
    // 4. Анимация появления формы
    setTimeout(() => {
        const loginCard = document.querySelector('.login-card');
        if (loginCard) {
            loginCard.style.opacity = '1';
            loginCard.style.transform = 'translateY(0)';
        }
    }, 100);
    
    // 5. Простое управление видео (опционально)
    const videoControlBtn = document.getElementById('videoControl');
    const bgVideo = document.getElementById('bgVideo');
    
    if (videoControlBtn && bgVideo) {
        videoControlBtn.addEventListener('click', function() {
            if (bgVideo.paused) {
                bgVideo.play();
                this.textContent = '🔇';
                this.title = 'Отключить видео';
            } else {
                bgVideo.pause();
                this.textContent = '▶️';
                this.title = 'Включить видео';
            }
        });
    }
    
    // 6. Добавляем класс has-value для заполненных полей
    const inputs = document.querySelectorAll('.form-input');
    inputs.forEach(input => {
        if (input.value.trim()) {
            input.classList.add('has-value');
        }
        
        input.addEventListener('input', function() {
            if (this.value.trim()) {
                this.classList.add('has-value');
            } else {
                this.classList.remove('has-value');
            }
        });
    });
});