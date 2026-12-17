# ========================================
# LearningPlatform — Push & Deploy
# Запуск: .\deploy.ps1
# ========================================

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "  LearningPlatform - Push & Deploy" -ForegroundColor Cyan
Write-Host "  =================================" -ForegroundColor Cyan
Write-Host ""

$status = git status --porcelain
if ([string]::IsNullOrWhiteSpace($status)) {
    Write-Host "  Нет изменений для отправки." -ForegroundColor Yellow
    exit 0
}

Write-Host "  Изменённые файлы:" -ForegroundColor Yellow
git status --short
Write-Host ""

$msg = Read-Host "  Описание изменений"
if ([string]::IsNullOrWhiteSpace($msg)) {
    $msg = "Обновление $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
}

Write-Host ""
Write-Host "  [1/3] Отправка в Git..." -ForegroundColor Yellow
git add -A
git commit -m "$msg"
git push origin main

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "  ОШИБКА: push не удался!" -ForegroundColor Red
    Write-Host "  Попробуйте: git pull origin main" -ForegroundColor Red
    Read-Host "  Нажмите Enter"
    exit 1
}

Write-Host "  [2/3] Ожидание обновления сервера (40 сек)..." -ForegroundColor Yellow
Start-Sleep -Seconds 40

Write-Host "  [3/3] Проверка сайта..." -ForegroundColor Yellow
try {
    $r = Invoke-WebRequest -Uri "http://192.168.51.221" -TimeoutSec 10 -UseBasicParsing
    Write-Host ""
    Write-Host "  ГОТОВО! Сайт обновлён (HTTP $($r.StatusCode))" -ForegroundColor Green
    Write-Host "  http://192.168.51.221" -ForegroundColor Green
    Write-Host ""
} catch {
    Write-Host ""
    Write-Host "  Сайт не отвечает - обратитесь к админу" -ForegroundColor Red
    Read-Host "  Нажмите Enter"
}
