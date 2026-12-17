# ========================================
# LearningPlatform — Автоматическая установка
# Запуск: правый клик → "Запустить с помощью PowerShell"
# ========================================

$ErrorActionPreference = "Continue"
$ProjectName = "LearningPlatform"
$ProjectPath = "$HOME\Desktop\$ProjectName"

Write-Host ""
Write-Host "  ========================================" -ForegroundColor Cyan
Write-Host "  LearningPlatform — Установка" -ForegroundColor Cyan
Write-Host "  ========================================" -ForegroundColor Cyan
Write-Host ""

# ==============================
# 1. ПРОВЕРКА И УСТАНОВКА GIT
# ==============================
Write-Host "  [1/6] Проверка Git..." -ForegroundColor Yellow
$gitOk = $false
try {
    $null = git --version 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  OK: Git установлен" -ForegroundColor Green
        $gitOk = $true
    }
} catch { }

if (-not $gitOk) {
    Write-Host "  Git не найден — устанавливаю..." -ForegroundColor Yellow
    try {
        winget install --id Git.Git -e --accept-source-agreements --accept-package-agreements
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
        Write-Host "  OK: Git установлен" -ForegroundColor Green
    } catch {
        Write-Host "  Не удалось установить Git." -ForegroundColor Red
        Write-Host "  Скачайте: https://git-scm.com/download/win" -ForegroundColor Red
        Read-Host "  Нажмите Enter"
        exit 1
    }
}

# ==============================
# 2. ПРОВЕРКА И УСТАНОВКА DOCKER
# ==============================
Write-Host "  [2/6] Проверка Docker..." -ForegroundColor Yellow
$dockerInstalled = $false
try {
    $null = docker --version 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  OK: Docker установлен" -ForegroundColor Green
        $dockerInstalled = $true
    }
} catch { }

if (-not $dockerInstalled) {
    Write-Host "  Docker не найден — устанавливаю..." -ForegroundColor Yellow
    try {
        winget install --id Docker.DockerDesktop -e --accept-source-agreements --accept-package-agreements
        Write-Host ""
        Write-Host "  Docker Desktop установлен!" -ForegroundColor Green
        Write-Host "  НУЖНА ПЕРЕЗАГРУЗКА компьютера." -ForegroundColor Red
        Write-Host "  После перезагрузки запустите Docker Desktop," -ForegroundColor Red
        Write-Host "  подождите ~30 сек и запустите этот скрипт снова." -ForegroundColor Red
        Read-Host "  Нажмите Enter"
        exit 0
    } catch {
        Write-Host "  Не удалось установить Docker." -ForegroundColor Red
        Write-Host "  Скачайте: https://www.docker.com/products/docker-desktop/" -ForegroundColor Red
        Read-Host "  Нажмите Enter"
        exit 1
    }
}

# Проверяем что Docker запущен
$dockerRunning = $false
try {
    $null = docker info 2>&1
    if ($LASTEXITCODE -eq 0) { $dockerRunning = $true }
} catch { }

if (-not $dockerRunning) {
    Write-Host "  Docker Desktop не запущен — запускаю..." -ForegroundColor Yellow
    Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe" -ErrorAction SilentlyContinue
    Write-Host "  Ожидание запуска Docker (до 60 сек)..." -ForegroundColor Yellow
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 2
        try {
            $null = docker info 2>&1
            if ($LASTEXITCODE -eq 0) { $dockerRunning = $true; break }
        } catch { }
    }
    if (-not $dockerRunning) {
        Write-Host "  Docker не запустился. Откройте вручную и попробуйте снова." -ForegroundColor Red
        Read-Host "  Нажмите Enter"
        exit 1
    }
}
Write-Host "  OK: Docker запущен" -ForegroundColor Green

# ==============================
# 3. НАСТРОЙКА GIT
# ==============================
Write-Host "  [3/6] Настройка Git..." -ForegroundColor Yellow
git config --global credential.helper manager 2>&1 | Out-Null
git config --global --add safe.directory $ProjectPath.Replace('\','/') 2>&1 | Out-Null
Write-Host "  OK" -ForegroundColor Green

# ==============================
# 4. КЛОНИРОВАНИЕ / СБРОС
# ==============================
Write-Host "  [4/6] Подготовка проекта..." -ForegroundColor Yellow

if (Test-Path "$ProjectPath\.git") {
    Write-Host ""
    Write-Host "  Проект уже установлен." -ForegroundColor Yellow
    Write-Host "  1 — Обновить (сохранить локальную БД)" -ForegroundColor White
    Write-Host "  2 — Полный сброс (удалить всё и начать заново)" -ForegroundColor White
    $choice = Read-Host "  Выберите (1 или 2)"

    Push-Location $ProjectPath
    if ($choice -eq "2") {
        Write-Host "  Полный сброс..." -ForegroundColor Yellow
        docker compose down -v 2>&1 | Out-Null
        Pop-Location
        Remove-Item -Recurse -Force $ProjectPath
        Write-Host ""
        $gitUser = Read-Host "  Введите ваш логин от Gitea"
        git clone "http://${gitUser}@gitea-nk-lxc.nk.asp-aqua.local:3000/nkadmin/LearningPlatform.git" $ProjectPath 2>&1
        Push-Location $ProjectPath
        Write-Host "  OK: проект пересоздан" -ForegroundColor Green
    } else {
        Write-Host "  Обновление..." -ForegroundColor Yellow
        git pull origin main 2>&1
        Write-Host "  OK: проект обновлён" -ForegroundColor Green
    }
    Pop-Location
} else {
    if (Test-Path $ProjectPath) {
        Remove-Item -Recurse -Force $ProjectPath
    }
    Write-Host ""
    $gitUser = Read-Host "  Введите ваш логин от Gitea"
    Write-Host "  Клонирование (Git спросит пароль)..." -ForegroundColor Yellow
    git clone "http://${gitUser}@gitea-nk-lxc.nk.asp-aqua.local:3000/nkadmin/LearningPlatform.git" $ProjectPath 2>&1

    if (-not (Test-Path "$ProjectPath\.git")) {
        Write-Host "  Ошибка клонирования! Проверьте логин и пароль." -ForegroundColor Red
        Read-Host "  Нажмите Enter"
        exit 1
    }
    Write-Host "  OK: проект склонирован" -ForegroundColor Green
}

# ==============================
# 5. СОЗДАНИЕ .env
# ==============================
Write-Host "  [5/6] Настройка окружения..." -ForegroundColor Yellow
Push-Location $ProjectPath

if (-not (Test-Path ".env")) {
    Copy-Item .env.example .env
    Write-Host "  OK: .env создан" -ForegroundColor Green
} else {
    Write-Host "  OK: .env уже есть" -ForegroundColor Green
}

# ==============================
# 6. ЗАПУСК
# ==============================
Write-Host "  [6/6] Запуск Docker (1-3 минуты)..." -ForegroundColor Yellow
docker compose up -d --build 2>&1

Write-Host "  Ожидание запуска сайта..." -ForegroundColor Yellow
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 2
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8000" -TimeoutSec 3 -UseBasicParsing
        if ($r.StatusCode -eq 200) { $ready = $true; break }
    } catch { }
}

Pop-Location

if ($ready) {
    Write-Host ""
    Write-Host "  ========================================" -ForegroundColor Green
    Write-Host "  ГОТОВО! Сайт запущен!" -ForegroundColor Green
    Write-Host "  ========================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Сайт:     http://localhost:8000" -ForegroundColor White
    Write-Host "  Email:    admin@test.local" -ForegroundColor White
    Write-Host "  Пароль:   admin123" -ForegroundColor White
    Write-Host "  Папка:    $ProjectPath" -ForegroundColor White
    Write-Host ""
    Start-Process "http://localhost:8000"
} else {
    Write-Host ""
    Write-Host "  Сайт запускается дольше обычного..." -ForegroundColor Yellow
    Write-Host "  Подождите минуту и откройте: http://localhost:8000" -ForegroundColor Yellow
    Write-Host "  Email: admin@test.local / Пароль: admin123" -ForegroundColor Yellow
}

Write-Host ""
