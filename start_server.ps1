#!/usr/bin/env pwsh
# Скрипт запуска Flask сервера для управления прогрессом изучения C++

Write-Host "🚀 Запуск сервера управления прогрессом..." -ForegroundColor Cyan
Write-Host ""

# Проверка наличия Python
try {
    $pythonVersion = python --version
    Write-Host "✅ Python найден: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "❌ Python не найден! Установите Python 3.7+" -ForegroundColor Red
    exit 1
}

# Проверка зависимости Flask
try {
    python -c "import flask" 2>$null
    Write-Host "✅ Flask установлен" -ForegroundColor Green
} catch {
    Write-Host "⚠️ Flask не найден. Устанавливаю зависимости..." -ForegroundColor Yellow
    pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Write-Host "❌ Ошибка установки зависимостей" -ForegroundColor Red
        exit 1
    }
    Write-Host "✅ Зависимости установлены" -ForegroundColor Green
}

Write-Host ""
Write-Host "🌐 Запуск сервера..." -ForegroundColor Cyan
Write-Host "📍 Откройте: http://localhost:5000" -ForegroundColor Yellow
Write-Host ""
Write-Host "⚡ Для остановки нажмите Ctrl+C" -ForegroundColor Gray
Write-Host ""

# Запуск Flask
python app.py

