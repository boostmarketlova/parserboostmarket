# 📋 FILES_MANIFEST.md — Полный список файлов проекта

## 🚀 ГЛАВНЫЕ СКРИПТЫ

### 1. `crawler_hierarchical.py` ⭐ **ГЛАВНЫЙ**
- **Размер:** ~500 строк
- **Класс:** `KingboostCrawler`
- **Методы:**
  - `scrape_games_index()` — парсит список игр со страницы kingboost.net/
  - `scrape_categories(game_url)` — парсит категории (вкладки)
  - `scrape_services(category_url)` — парсит услуги с lazy-loading
  - `scrape_calculator(service_url)` — парсит калькулятор опций
  - `export_excel()` — экспорт в Excel с openpyxl
  - `crawl()` — главная функция координации
- **Выход:** `kingboost_data.json` + `kingboost_data.xlsx`
- **Время:** 5-30 минут в зависимости от параметров

---

### 2. `quickstart.py` ⭐ **БЫСТРЫЙ СТАРТ**
- **Размер:** ~50 строк
- **Назначение:** Автоматический запуск с проверкой зависимостей
- **Команда:** `python quickstart.py`
- **Что делает:**
  1. Проверяет Python версию (3.8+)
  2. Устанавливает requirements.txt
  3. Запускает `crawler_hierarchical.py --games eft --excel`
  4. Показывает результаты
- **Время:** ~10 минут

---

### 3. `scrape_batch_with_storage.py`
- **Размер:** ~400 строк
- **Назначение:** Пакетный краул услуг без иерархии
- **Входные данные:** Файл со списком URL услуг
- **Выходные данные:**
  - JSON Lines (результаты.jsonl)
  - CSV (результаты.csv)
  - SQLite (результаты.db)
- **Особенности:**
  - Экспорт в три формата одновременно
  - CSV для Excel анализа
  - SQLite для SQL запросов

---

### 4. `scrape_pantheon_fixed.py`
- **Размер:** ~200 строк
- **Назначение:** Парсить ОДНУ услугу и её калькулятор
- **Входные данные:** URL услуги (--url)
- **Выходные данные:** JSON с калькулятором
- **Использование:** Тестирование, отладка, одна услуга

---

## 📚 ДОКУМЕНТАЦИЯ (ЧИТАЙ В ЭТОМ ПОРЯДКЕ!)

### 1. `FIRST_RUN.md` 📖 **НАЧНИ ОТСЮДА!**
- **Для:** Новичков (первый запуск)
- **Содержит:**
  - Пошаговые инструкции (5 шагов)
  - Установка зависимостей
  - Первый запуск с `quickstart.py`
  - Проверка результатов в Excel
  - Решение проблем
- **Читать:** 10 мин

---

### 2. `README_HIERARCHICAL.md` 📖 **ПОЛНОЕ РУКОВОДСТВО**
- **Для:** Все пользователи
- **Содержит:**
  - Быстрый старт (3 примера)
  - Описание Excel структуры
  - JSON structure примеры
  - Все опции скрипта
  - Примеры использования
  - Анализ в Excel
- **Читать:** 15 мин

---

### 3. `ARCHITECTURE.md` 🏗️ **ТЕХНИЧЕСКОЕ РУКОВОДСТВО**
- **Для:** Разработчики, тех. специалисты
- **Содержит:**
  - Диаграмма структуры данных
  - Процесс краула (блок-схема)
  - Нумерация (система)
  - Селекторы CSS (для отладки)
  - Времена краула
  - Защита от Cloudflare
  - Как отладить селекторы
- **Читать:** 10 мин

---

### 4. `SCRIPTS_GUIDE.md` 📚 **СПРАВОЧНИК СКРИПТОВ**
- **Для:** Выбор правильного скрипта
- **Содержит:**
  - Описание всех 4 скриптов
  - Когда использовать каждый
  - Примеры команд
  - Сценарии использования
  - Форматы выходных данных
  - Решение проблем
- **Читать:** 10 мин

---

### 5. `PROJECT_OVERVIEW.md` 🎯 **ПОЛНЫЙ ОБЗОР**
- **Для:** Менеджеры, интеграторы
- **Содержит:**
  - Цель проекта
  - Структура файлов
  - Сравнение скриптов
  - Workflow
  - Выходные форматы
  - Использование результатов
- **Читать:** 15 мин

---

### 6. `README_FULL.md` 📖 **СТАРАЯ ДОКУМЕНТАЦИЯ**
- **Для:** Архив (использовалась в v1.0)
- **Содержит:** Информацию о batch парсере без иерархии

---

## 📁 КОНФИГУРАЦИЯ

### `requirements.txt`
```
playwright
openpyxl
```
- **Использование:** `pip install -r requirements.txt`

---

### `urls_example.txt`
```
https://kingboost.net/destiny-boost/raids/pantheon-carry/
https://kingboost.net/destiny-boost/dungeons-destiny-2/
https://kingboost.net/destiny-boost/trials-of-osiris/
```
- **Использование:** Пример для `scrape_batch_with_storage.py --urls-file urls_example.txt`

---

## 📊 ВЫХОДНЫЕ ФАЙЛЫ (ГЕНЕРИРУЮТСЯ)

### При запуске `quickstart.py`:
```
eft_data.json      (~10-20 MB)  — Raw данные игры EFT
eft_data.xlsx      (~1-2 MB)    — Excel таблица EFT
```

### При запуске `crawler_hierarchical.py --all`:
```
kingboost_data.json      (~100-200 MB)  — Все игры (raw)
kingboost_data.xlsx      (~10-20 MB)    — Все игры (Excel)
kingboost_data.db        (~50 MB)       — SQLite БД (если --sqlite)
```

### При запуске `scrape_batch_with_storage.py --all`:
```
results.jsonl      (~50-100 MB)  — JSON Lines (построчно)
results.csv        (~20-50 MB)   — CSV таблица
results.db         (~30-60 MB)   — SQLite БД
```

---

## 🗂️ ПОЛНАЯ СТРУКТУРА ПАПКИ

```
c:\Users\User\Desktop\boost\
│
├── 📄 СКРИПТЫ (4 шт)
│   ├── crawler_hierarchical.py           ⭐ ГЛАВНЫЙ (500 строк)
│   ├── quickstart.py                     ⭐ БЫСТРЫЙ СТАРТ (50 строк)
│   ├── scrape_batch_with_storage.py      (400 строк)
│   └── scrape_pantheon_fixed.py          (200 строк)
│
├── 📚 ДОКУМЕНТАЦИЯ (7 файлов)
│   ├── FIRST_RUN.md                      ← НАЧНИТЕ ОТСЮДА!
│   ├── README_HIERARCHICAL.md
│   ├── ARCHITECTURE.md
│   ├── SCRIPTS_GUIDE.md
│   ├── PROJECT_OVERVIEW.md
│   ├── FILES_MANIFEST.md                 ← Вы здесь
│   └── README_FULL.md                    (старая версия)
│
├── ⚙️ КОНФИГУРАЦИЯ
│   ├── requirements.txt                  (pip install)
│   ├── urls_example.txt                  (примеры URL)
│   └── .venv/                            (виртуальное окружение)
│
└── 📊 РЕЗУЛЬТАТЫ (генерируются автоматически)
    ├── eft_data.json / .xlsx
    ├── kingboost_data.json / .xlsx / .db
    └── results.json / .csv / .db
```

---

## 📖 РЕКОМЕНДУЕМЫЙ ПОРЯДОК ЧТЕНИЯ

### День 1: Введение (40 мин)
1. ✅ Прочитайте **FIRST_RUN.md** (10 мин)
2. ✅ Запустите **quickstart.py** (10 мин)
3. ✅ Проверьте результаты в Excel (5 мин)
4. ✅ Прочитайте **README_HIERARCHICAL.md** (15 мин)

### День 2: Углубленное изучение (45 мин)
1. ✅ Прочитайте **ARCHITECTURE.md** (10 мин)
2. ✅ Запустите `crawler_hierarchical.py --all` (30 мин)
3. ✅ Анализируйте результаты в Excel (5 мин)

### День 3+: Использование (по мере необходимости)
1. ✅ Обращайтесь к **SCRIPTS_GUIDE.md** для выбора скрипта
2. ✅ Используйте **ARCHITECTURE.md** для отладки селекторов
3. ✅ Обращайтесь к **PROJECT_OVERVIEW.md** для интеграции

---

## 🎯 КАКОЙ ФАЙЛ ЧИТАТЬ В ЗАВИСИМОСТИ ОТ ВОПРОСА

| Вопрос | Читайте |
|--------|---------|
| "Как запустить парсер?" | FIRST_RUN.md |
| "Как использовать результаты в Excel?" | README_HIERARCHICAL.md |
| "Как выбрать правильный скрипт?" | SCRIPTS_GUIDE.md |
| "Какой селектор использовать?" | ARCHITECTURE.md |
| "Как устроен парсер?" | ARCHITECTURE.md |
| "Чем отличаются скрипты?" | SCRIPTS_GUIDE.md |
| "Я хочу обзор всего проекта" | PROJECT_OVERVIEW.md |

---

## 📊 СТАТИСТИКА ПРОЕКТА

```
Общее количество кода:      ~1200 строк (Python)
Документация:               ~3000 строк (Markdown)
Время разработки:           2-3 часа
Поддерживаемые форматы:    JSON, Excel, SQLite, CSV
Поддерживаемые ОС:         Windows, macOS, Linux
Минимум Python:            3.8
Примерное время краула:    5-30 мин (зависит от игр)
```

---

## ✨ КЛЮЧЕВЫЕ ФАЙЛЫ ДЛЯ РАЗНЫХ РОЛЕЙ

### Для НОВИЧКА:
1. FIRST_RUN.md
2. quickstart.py
3. README_HIERARCHICAL.md

### Для ОПЫТНОГО ПОЛЬЗОВАТЕЛЯ:
1. SCRIPTS_GUIDE.md
2. crawler_hierarchical.py
3. ARCHITECTURE.md

### Для РАЗРАБОТЧИКА:
1. ARCHITECTURE.md
2. crawler_hierarchical.py (исходный код)
3. requirements.txt

### Для МЕНЕДЖЕРА:
1. PROJECT_OVERVIEW.md
2. FILES_MANIFEST.md (этот файл)
3. SCRIPTS_GUIDE.md

---

## 🚀 БЫСТРАЯ ССЫЛКА

```bash
# Новичок? Начните здесь:
python quickstart.py

# Опытный пользователь?
python crawler_hierarchical.py --games eft d2 --all

# Нужны URL услуг?
python scrape_batch_with_storage.py --urls-file urls.txt --all
```

---

## 📞 ПОДДЕРЖКА

- **Ошибка селектора?** → Смотрите ARCHITECTURE.md
- **Как выбрать скрипт?** → Смотрите SCRIPTS_GUIDE.md
- **Первый запуск?** → Смотрите FIRST_RUN.md
- **Хочу понять архитектуру?** → Смотрите PROJECT_OVERVIEW.md

---

**Файл создан:** 2026-08-11  
**Статус:** Up-to-date ✅  
**Версия проекта:** 2.0 (Hierarchical)
