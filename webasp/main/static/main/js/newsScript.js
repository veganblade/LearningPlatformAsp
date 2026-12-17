document.addEventListener('DOMContentLoaded', function() {

    // === РЕАКЦИИ ===
    document.querySelectorAll('.reaction-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const newsId = this.dataset.news;
            const reaction = this.dataset.reaction;
            const csrf = document.querySelector('[name=csrfmiddlewaretoken]')?.value || getCsrfToken();

            fetch(`/api/news/${newsId}/react/`, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrf,
                    'Content-Type': 'application/x-www-form-urlencoded',
                },
                body: `reaction=${reaction}`
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    for (const [key, count] of Object.entries(data.counts)) {
                        const countEl = document.getElementById('reaction-count-' + key);
                        if (countEl) countEl.textContent = count;
                    }
                    document.querySelectorAll('.reaction-btn').forEach(b => b.classList.remove('active'));
                    if (data.user_reaction) {
                        const activeBtn = document.querySelector(`.reaction-btn[data-reaction="${data.user_reaction}"]`);
                        if (activeBtn) activeBtn.classList.add('active');
                        animateReaction(this, reaction);
                    }
                }
            })
            .catch(err => console.error('Ошибка:', err));
        });
    });

    function animateReaction(btn, reaction) {
        const emoji = btn.dataset.emoji || btn.textContent.trim().charAt(0);
        const rect = btn.getBoundingClientRect();
        const flyEl = document.createElement('div');
        flyEl.className = 'flying-emoji';
        flyEl.textContent = emoji;
        flyEl.style.position = 'fixed';
        flyEl.style.left = (rect.left + rect.width/2 - 20) + 'px';
        flyEl.style.top = (rect.top - 10) + 'px';
        flyEl.style.fontSize = '40px';
        flyEl.style.pointerEvents = 'none';
        flyEl.style.zIndex = '9999';
        flyEl.style.transition = 'all 1.2s cubic-bezier(0.2, 0.8, 0.4, 1)';
        document.body.appendChild(flyEl);

        requestAnimationFrame(() => {
            flyEl.style.transform = 'translateY(-200px) scale(1.8)';
            flyEl.style.opacity = '0';
        });

        setTimeout(() => flyEl.remove(), 1500);
    }

    // === КОММЕНТАРИИ ===
    const commentForm = document.getElementById('comment-form');
    if (commentForm) {
        commentForm.addEventListener('submit', function(e) {
            e.preventDefault();
            const newsId = this.dataset.news;
            const textarea = this.querySelector('textarea');
            const text = textarea.value.trim();
            if (!text) return;
            const csrf = document.querySelector('[name=csrfmiddlewaretoken]')?.value || getCsrfToken();

            fetch(`/api/news/${newsId}/comment/`, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrf,
                    'Content-Type': 'application/x-www-form-urlencoded',
                },
                body: `text=${encodeURIComponent(text)}`
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    const commentList = document.getElementById('comment-list');
                    // Удаляем сообщение "Пока нет комментариев"
                    const noComments = commentList.querySelector('.no-comments');
                    if (noComments) noComments.remove();

                    const newComment = document.createElement('div');
                    newComment.className = 'comment-item';
                    newComment.id = 'comment-' + data.comment.id;

                    let avatarHtml;
                    if (data.comment.user_photo_url) {
                        avatarHtml = `<img src="${data.comment.user_photo_url}" alt="Аватар">`;
                    } else {
                        avatarHtml = data.comment.user_initials;
                    }

                    let deleteBtn = '';
                    if (data.comment.is_owner) {
                        deleteBtn = `<button class="delete-comment-btn" data-comment-id="${data.comment.id}" data-news-id="${newsId}" title="Удалить комментарий">🗑️</button>`;
                    }

                    newComment.innerHTML = `
                        <div class="comment-avatar">${avatarHtml}</div>
                        <div class="comment-body">
                            <div class="comment-header">
                                <strong>${data.comment.user_full_name}</strong>
                                <span class="comment-date">${data.comment.created_at}</span>
                                ${deleteBtn}
                            </div>
                            <p>${data.comment.text}</p>
                        </div>
                    `;
                    commentList.appendChild(newComment);
                    textarea.value = '';

                    const countEl = document.getElementById('comments-count');
                    if (countEl) {
                        countEl.textContent = parseInt(countEl.textContent) + 1;
                    }
                }
            })
            .catch(err => console.error('Ошибка комментария:', err));
        });
    }

    // === УДАЛЕНИЕ КОММЕНТАРИЯ (делегирование) ===
    document.addEventListener('click', function(e) {
        const deleteBtn = e.target.closest('.delete-comment-btn');
        if (!deleteBtn) return;

        const commentId = deleteBtn.dataset.commentId;
        const newsId = deleteBtn.dataset.newsId;
        const csrf = document.querySelector('[name=csrfmiddlewaretoken]')?.value || getCsrfToken();

        if (!confirm('Удалить комментарий?')) return;

        fetch(`/api/news/${newsId}/comment/${commentId}/delete/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': csrf,
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            body: `csrfmiddlewaretoken=${csrf}`
        })
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                const commentItem = document.getElementById('comment-' + commentId);
                if (commentItem) commentItem.remove();
                const countEl = document.getElementById('comments-count');
                if (countEl) {
                    countEl.textContent = data.comments_count;
                }
            } else {
                alert('Ошибка удаления комментария: ' + (data.error || 'Неизвестная ошибка'));
            }
        })
        .catch(err => {
            console.error('Ошибка удаления комментария:', err);
            alert('Не удалось удалить комментарий. Попробуйте снова.');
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
        return cookieValue;
    }
});