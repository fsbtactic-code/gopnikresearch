# 🍌 Banana Intelligence Suite — Детальный установочный гид

---

## ВАРИАНТ А — Установка через Claude Code (рекомендуется)

Скопируй **весь блок** ниже и вставь в чат **Claude Code** (не Claude.ai):

---

### 🪟 Windows — промпт для Claude Code

```
Установи Banana Intelligence Suite. Следуй каждому шагу точно.

## ШАГ 1. Проверь Python

Выполни:
python --version

Если вывод — Python 3.8 или выше → переходи к шагу 2.
Если python не найден или версия ниже 3.8:
  - Скачай Python с https://www.python.org/downloads/
  - При установке ОБЯЗАТЕЛЬНО поставь галочку "Add Python to PATH"
  - После установки перезапусти Claude Code и начни заново

## ШАГ 2. Проверь git

Выполни:
git --version

Если git не найден:
  - Скачай с https://git-scm.com/download/win
  - Установи с настройками по умолчанию
  - После установки перезапусти Claude Code и начни заново

## ШАГ 3. Клонируй репозиторий

Выполни:
git clone https://github.com/fsbtactic-code/gopnikresearch "%USERPROFILE%\gopnikresearch"

Если папка уже существует — выполни:
git -C "%USERPROFILE%\gopnikresearch" pull

## ШАГ 4. Запусти установщик

Выполни:
python "%USERPROFILE%\gopnikresearch\install.py" --local

Установщик выполнит:
- Проверку всех 8 скриптов
- Создание папки %USERPROFILE%\.claude\commands\
- Установку 3 скиллов (banana-persona, banana-audience, banana-mass)
- Синтаксис-тест всех скриптов

## ШАГ 5. Убедись что скиллы установлены

Проверь что эти файлы существуют:
- %USERPROFILE%\.claude\commands\banana-persona.md
- %USERPROFILE%\.claude\commands\banana-audience.md
- %USERPROFILE%\.claude\commands\banana-mass.md

Если файлы есть — установка прошла успешно.

## ШАГ 6. Финальная проверка

Выполни:
python "%USERPROFILE%\gopnikresearch\persona_digest.py" --help
python "%USERPROFILE%\gopnikresearch\persona_interpreter.py" --help

Оба должны вывести справку без ошибок.

Установка завершена! Теперь доступны скиллы:
/banana-persona <путь к user-XXXXX-messages.json>
/banana-audience <файл1.json> <файл2.json>
/banana-mass
```

---

### 🍎 macOS — промпт для Claude Code

```
Установи Banana Intelligence Suite. Следуй каждому шагу точно.

## ШАГ 1. Проверь Python

Выполни:
python3 --version

Если вывод — Python 3.8 или выше → переходи к шагу 2.
Если python3 не найден или версия ниже 3.8:
  Выполни: brew install python3
  Если brew не установлен, сначала выполни:
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

## ШАГ 2. Проверь git

Выполни:
git --version

Если git не найден — выполни:
xcode-select --install

## ШАГ 3. Клонируй репозиторий

Выполни:
git clone https://github.com/fsbtactic-code/gopnikresearch ~/gopnikresearch

Если папка уже существует — выполни:
git -C ~/gopnikresearch pull

## ШАГ 4. Запусти установщик

Выполни:
python3 ~/gopnikresearch/install.py --local

Установщик выполнит:
- Проверку всех 8 скриптов
- Создание папки ~/.claude/commands/
- Установку 3 скиллов (banana-persona, banana-audience, banana-mass)
- Синтаксис-тест всех скриптов

## ШАГ 5. Убедись что скиллы установлены

Проверь:
ls ~/.claude/commands/banana-*.md

Должны появиться 3 файла: banana-persona.md, banana-audience.md, banana-mass.md

## ШАГ 6. Финальная проверка

Выполни:
python3 ~/gopnikresearch/persona_digest.py --help
python3 ~/gopnikresearch/persona_interpreter.py --help

Оба должны вывести справку без ошибок.

Установка завершена! Теперь доступны скиллы:
/banana-persona <путь к user-XXXXX-messages.json>
/banana-audience <файл1.json> <файл2.json>
/banana-mass
```

---

## ВАРИАНТ Б — Ручная установка

### Windows (PowerShell)

```powershell
# 1. Клонировать
git clone https://github.com/fsbtactic-code/gopnikresearch "$env:USERPROFILE\gopnikresearch"

# 2. Установить
python "$env:USERPROFILE\gopnikresearch\install.py" --local

# 3. Проверить скиллы
Get-ChildItem "$env:USERPROFILE\.claude\commands\banana-*.md"
```

### macOS / Linux (Terminal)

```bash
# 1. Клонировать
git clone https://github.com/fsbtactic-code/gopnikresearch ~/gopnikresearch

# 2. Установить
python3 ~/gopnikresearch/install.py --local

# 3. Проверить скиллы
ls ~/.claude/commands/banana-*.md
```

---

## Что делает установщик — подробно

```
install.py --local
    │
    ├─ Шаг 1: Проверяет Python >= 3.8
    │         Если не OK → выводит ссылку для скачивания и прерывает
    │
    ├─ Шаг 2: Проверяет наличие всех 8 скриптов в папке
    │         persona_digest.py, persona_interpreter.py,
    │         persona_report.py, audience_digest.py,
    │         audience_report.py, inject_analysis.py,
    │         banana_launcher.py, setup.py → если нет — ошибка
    │
    ├─ Шаг 3: Создаёт ~/.claude/commands/ (если не существует)
    │         Записывает banana-persona.md, banana-audience.md, banana-mass.md
    │         Каждый файл содержит полный алгоритм работы скилла
    │
    ├─ Шаг 4: Синтаксис-тест через py_compile
    │         Проверяет 5 основных скриптов на синтаксические ошибки
    │
    └─ Шаг 5: Выводит гид по использованию с точными путями
```

---

## После установки — как использовать

### Анализ одного пользователя
```
/banana-persona C:\Users\Alina\Downloads\user-12345-messages.json
```
**Что произойдёт:**
1. Запустится `persona_report.py` → создастся HTML отчёт (тепловая карта, радар, облако слов)
2. Запустится `persona_interpreter.py` → Python вычислит хронотип, лингвистику, аномалии
3. Claude получит ~700 токенов готовых выводов → напишет 7 блоков маркетингового анализа
4. `inject_analysis.py` вставит AI-блоки в HTML
5. Итоговый HTML откроется в браузере

### Анализ аудитории (2+ пользователя)
```
/banana-audience C:\path\user-1.json C:\path\user-2.json C:\path\user-3.json
```

### Массовый анализ (10+ файлов) — GUI
```
/banana-mass
```
Откроется окно с кнопками "Добавить файлы" / "Выбрать папку"

---

## Обновление

```powershell
# Windows
git -C "$env:USERPROFILE\gopnikresearch" pull
python "$env:USERPROFILE\gopnikresearch\setup.py"
```

```bash
# macOS / Linux
git -C ~/gopnikresearch pull
python3 ~/gopnikresearch/setup.py
```

---

## Требования

| | Требование | Где взять |
|---|---|---|
| ✅ | Python 3.8+ | https://www.python.org/downloads/ |
| ✅ | git | https://git-scm.com/ |
| ✅ | Claude Code | claude.ai/code |
| ✅ | Интернет | Для Google Fonts в отчётах (опционально) |
| ❌ | pip-пакеты | **Не нужны** — только стандартная библиотека |
| ❌ | Node.js | **Не нужен** |
| ❌ | Docker | **Не нужен** |

---

## Частые проблемы

### `python` не найден на Windows
→ Установи Python с python.org, поставь галочку **"Add to PATH"**  
→ Перезапусти PowerShell/Claude Code

### `git clone` требует логин
→ Репо публичный. Если спрашивает — нажми Cancel или используй HTTPS без логина

### Скиллы не появляются в Claude Code
→ **Перезапусти Claude Code** после установки — он читает скиллы при старте  
→ Проверь путь: должен быть `~/.claude/commands/`, а не `~/.claude/skills/`

### `tkinter` ошибка при запуске `banana_launcher.py`
→ Tkinter не установлен. На Ubuntu: `sudo apt install python3-tk`  
→ Скилл `/banana-mass` использует GUI — без tkinter недоступен, остальные работают

### HTML отчёт не открывается
→ Найди файл `*_report.html` рядом с JSON-файлом → открой вручную в браузере
