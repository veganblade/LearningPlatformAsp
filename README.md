# Главное меню — ASP Aqua Learning

Образовательная платформа на Django + Docker + PostgreSQL.

| | |
|---|---|
| **Сайт** | http://learning.nk.asp-aqua.local/ |
| **Gitea** | http://gitea-nk-lxc.nk.asp-aqua.local:3000/nkadmin/LearningPlatform |

---

## Как это работает

- **Локально** — разработчик клонирует проект, запускает через Docker, тестирует у себя на `localhost:8000`
- **При `git push`** — код автоматически заливается на сервер (192.168.51.221) через webhook
- **Media файлы** (видео, документы, изображения курсов) на сервере хранятся на сетевой шаре Windows (`\\files-nk-vm.nk.asp-aqua.local\edu-nk-lxc$\LearningPlatform\media`). Локально у разработчиков media лежит просто в `webasp/media/`

---

## Первоначальная настройка (один раз)

Установите [Git](https://git-scm.com/download/win) и [Docker Desktop](https://www.docker.com/products/docker-desktop/).

Откройте PowerShell и выполните команду чтобы Git запомнил пароль:
```powershell
git config --global credential.helper manager
```

Затем клонируйте проект:
```powershell
git clone http://gitea-nk-lxc.nk.asp-aqua.local:3000/nkadmin/LearningPlatform.git
cd LearningPlatform
Copy-Item .env.example .env
docker-compose up --build
```

При первом клонировании Git спросит логин/пароль от Gitea — введите свои. Больше спрашивать не будет.

Сайт откроется на http://localhost:8000. Для остановки — `Ctrl+C`.

Тестовый пользователь создаётся автоматически: логин `admin`, пароль `admin123`

---

## Ежедневная работа

1. Перед началом: `git pull origin main`
2. Запуск: `docker-compose up`
3. Правьте файлы в папке `webasp/` (шаблоны, стили, views)
4. Проверяйте результат локально на http://localhost:8000
5. Когда всё работает — отправляйте на сервер

---

## Отправка изменений на сервер

### Способ 1 — скрипт (проще)

Запустите `deploy.ps1` из папки проекта. Он сам сделает commit, push и проверит сервер.
```powershell
.\deploy.ps1
```

### Способ 2 — вручную
```powershell
git add -A
git commit -m "Описание изменений"
git push origin main
```

> **Через 30–60 секунд после push сайт на сервере обновится автоматически.**

---

## Что можно менять, а что нет

| ✅ Можно менять | ❌ Не трогать |
|---|---|
| `webasp/main/templates/` — HTML | `docker-compose.yml` |
| `webasp/main/static/css/` — стили | `Dockerfile` |
| `webasp/main/static/js/` — скрипты | `.env` / `.env.example` |
| `webasp/main/views.py` — логика | `.gitignore` |
| `webasp/main/models.py` — модели | `deploy.ps1` |
| `webasp/main/urls.py` — маршруты | `requirements.txt` |

---
