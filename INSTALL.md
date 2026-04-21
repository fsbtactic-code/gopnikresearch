# 🍌 Banana Intelligence Suite — Install Guide

## Один промпт для установки через Claude Code

Скопируй и вставь в **Claude Code** (не в Claude.ai, а именно в Claude Code CLI/Desktop):

```
Установи Banana Intelligence Suite:

1. Клонируй репозиторий:
git clone https://github.com/fsbtactic-code/gopnikresearch ~/gopnikresearch

2. Запусти установщик:
python ~/gopnikresearch/install.py

После установки будут доступны скиллы:
/banana-persona — анализ одного пользователя
/banana-audience — анализ аудитории (несколько файлов)
/banana-mass — GUI для массового анализа
```

---

## Ручная установка (Windows PowerShell)

```powershell
# 1. Клонировать репозиторий
git clone https://github.com/fsbtactic-code/gopnikresearch "$HOME\gopnikresearch"

# 2. Установить
python "$HOME\gopnikresearch\install.py"
```

## Ручная установка (macOS / Linux)

```bash
# 1. Клонировать репозиторий
git clone https://github.com/fsbtactic-code/gopnikresearch ~/gopnikresearch

# 2. Установить
python3 ~/gopnikresearch/install.py
```

---

## Что делает установщик

1. ✅ Проверяет Python 3.8+
2. ✅ Клонирует репозиторий с GitHub
3. ✅ Проверяет все 8 скриптов
4. ✅ Устанавливает 3 скилла в `~/.claude/commands/`
5. ✅ Проверяет синтаксис всех скриптов
6. ✅ Выводит инструкцию по использованию

---

## Если уже установлено — обновление

```bash
# Windows
python "$HOME\gopnikresearch\install.py" --update

# macOS / Linux
python3 ~/gopnikresearch/install.py --update
```

---

## Установка из текущей папки (если уже скачал вручную)

```bash
python install.py --local
```

---

## Требования

| Требование | Версия |
|------------|--------|
| Python | 3.8+ |
| git | любая |
| Claude Code | актуальная |
| Библиотеки Python | только стандартная библиотека (json, re, math, subprocess, tkinter) |

> **Нет внешних pip-зависимостей!** Всё работает на чистом Python.

---

## После установки — Claude Code скиллы

| Скилл | Описание |
|-------|---------|
| `/banana-persona <path.json>` | Полный HTML-отчёт + AI-анализ одного пользователя |
| `/banana-audience <f1.json> <f2.json>` | Аудиторный отчёт по нескольким пользователям |
| `/banana-mass` | Открывает GUI для выбора 10+ файлов |
