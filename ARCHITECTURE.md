# Архитектура иерархического парсера Kingboost

## 🏗️ Структура данных

```
┌─────────────────────────────────────────────────┐
│            KINGBOOST GAMES INDEX                │
│         https://kingboost.net/                  │
└─────────────────────────────────────────────────┘
                         ↓
            ┌─────────────────────────┐
            │  Game (1, 2, 3...)      │
            │  EFT, D2, Tarkov...     │
            │  https://kingboost.net/eft/
            └─────────────────────────┘
                         ↓
          ┌──────────────────────────────┐
          │ Category (1.1, 1.2...)       │
          │ Currencies, Raids, Leveling  │
          │ https://.../eft-currencies/  │
          └──────────────────────────────┘
                         ↓
         ┌───────────────────────────────┐
         │ Service (1.1.1, 1.1.2...)     │
         │ "Roubles Farm", "Loot Guide"  │
         │ €8.49                         │
         │ https://.../roubles-farm/     │
         └───────────────────────────────┘
                         ↓
        ┌────────────────────────────────┐
        │ Calculator (1.1.1.1, 1.1.1.2)  │
        │ [DIFFICULTY] [QUANTITY] [etc]  │
        │ • PvP €5.49                    │
        │ • PvE €8.40                    │
        │ • PMC €12.00                   │
        └────────────────────────────────┘
```

## 🔄 Процесс краула

```python
1. scrape_games_index()
   └─→ GET https://kingboost.net/
   └─→ Найти ссылки на игры (/eft/, /d2/, ...)
   └─→ Вернуть список: [{slug: "eft", url: "...", name: "EFT"}, ...]

2. FOR EACH GAME:
   └─→ scrape_categories(game_url)
      └─→ GET https://kingboost.net/eft/
      └─→ Найти вкладки категорий (tab, button, nav-link)
      └─→ Вернуть: [{name: "Currencies", url: "..."}, ...]
      
   3. FOR EACH CATEGORY:
      └─→ scrape_services(category_url)
         └─→ GET https://kingboost.net/eft/eft-currencies/
         └─→ Скроллить страницу до загрузки всех услуг
         └─→ Найти карточки (.services-item, .service-card)
         └─→ Вернуть: [{name: "Roubles Farm", price: "€8.49", url: "..."}, ...]
         
      4. FOR EACH SERVICE:
         └─→ scrape_calculator(service_url)
            └─→ GET https://kingboost.net/eft/.../roubles-farm/
            └─→ Найти div#productOptions
            └─→ Парсить все группы опций
            └─→ Вернуть: {option_groups: [...]}

SAVE:
└─→ JSON: kingboost_data.json (raw иерархия)
└─→ EXCEL: kingboost_data.xlsx (красивая таблица с нумерацией)
```

## 📊 Нумерация

**Система сквозной нумерации:**

```
1              ← Игра 1 (EFT)
1.1            ← Категория 1 в игре 1
1.1.1          ← Услуга 1 в категории 1.1
1.1.1.1        ← Группа опций 1 в услуге 1.1.1
1.1.1.1.1      ← Опция 1 в группе 1.1.1.1

2              ← Игра 2 (D2)
2.1            ← Категория 1 в игре 2
2.1.1          ← Услуга 1 в категории 2.1
2.1.1.1        ← Группа опций 1
2.1.1.1.1      ← Опция 1
2.1.1.1.2      ← Опция 2
2.1.1.2        ← Группа опций 2
2.1.1.2.1      ← Опция 1 (в группе 2)
2.1.2          ← Услуга 2 в категории 2.1
```

## 🎯 Выходные форматы

### JSON (kingboost_data.json)
- Raw иерархические данные
- Полная информация (включая ошибки, timestamps)
- Удобен для обработки в Python/Node.js

**Размер:** 50-200 MB для полного краула

### Excel (kingboost_data.xlsx)
- Одна таблица со всеми данными
- Нумерация видна в каждой строке
- Синие заголовки, замороженная первая строка
- Ширина столбцов автоматически подобрана

**Размер:** 5-20 MB

**Примеры фильтрации в Excel:**
- Ctrl+F "1.1.1" → все из услуги 1.1.1
- Фильтр по "Game #" = 1 → только EFT
- Сортировка по "Price" → от дешевых к дорогим

## ⏱️ Время краула

```
Полный краул (все игры):      15-30 минут
Одна игра (EFT/D2):           5-10 минут
Одна категория:               1-3 минуты
Одна услуга с калькулятором: 10-30 секунд

Зависит от:
- Количества услуг в каждой категории
- Скорости интернета и сервера
- Задержки между запросами (--delay)
```

## 🛡️ Защита от блокировки

```python
# Автоматическая защита в коде:

1. User-Agent спуфинг
   USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)...'

2. Случайная задержка между запросами
   delay = args.delay + random.uniform(-0.5, 0.5)  # ±0.5 сек

3. Ожидание JS рендеринга
   page.goto(..., wait_until="domcontentloaded")
   time.sleep(2)  # дополнительно для Cloudflare

4. Реальный браузер (Chromium)
   browser = playwright.chromium.launch()
```

## 🔧 Если селекторы не работают

Селекторы в коде:
```python
# Категории (строка ~145)
tab_selectors = [
    "a.nav-link",           # Bootstrap
    "button.nav-link",      # Bootstrap button
    ".category-nav a",      # Custom class
    "[role='tab']",         # WAI-ARIA
    ".category-tabs a"      # Another custom
]

# Услуги (строка ~188)
"div.services-item",  # Primary
"div.service-card",   # Secondary
"div.product-card",   # Tertiary
"[data-service-id]"   # Fallback

# Калькулятор (строка ~248)
"div#productOptions"  # Primary (ВАЖНО!)
```

**Если селектор не работает:**
1. Откройте страницу в браузере
2. F12 → Elements
3. Найдите элемент руками
4. Скопируйте класс/id
5. Обновите селектор в коде
6. Запустите заново

## 📈 Масштабирование

**Для 1000+ услуг:**
1. Увеличьте `--delay` до 3-5 сек
2. Запустите краул ночью
3. Сохраняйте результаты incrementally (добавьте resume logic)

**Для production:**
1. Добавьте логирование в файл
2. Добавьте retry логику для неудачных URL
3. Используйте прокси (ScraperAPI, Bright Data)
4. Кэшируйте результаты (не парсить одну URL дважды)

## 🎓 Как использовать результаты

### Вариант 1: Анализ в Excel
1. Откройте `kingboost_data.xlsx`
2. AutoFilter → фильтруйте нужные игры/категории
3. Копируйте в Google Sheets для совместной работы

### Вариант 2: Обработка в Python
```python
import json

with open('kingboost_data.json') as f:
    data = json.load(f)

# Все услуги EFT (game 1)
eft_services = []
for cat in data['games'][0]['categories']:
    eft_services.extend(cat['services'])

# Средняя цена по категориям
for cat in data['games'][0]['categories']:
    prices = [s['price'] for s in cat['services']]
    avg = sum(...) / len(prices)
```

### Вариант 3: SQL БД
```bash
# Конвертировать в SQL
python export_to_sqlite.py kingboost_data.json kingboost.db

# Запрос
sqlite3 kingboost.db "SELECT * FROM services WHERE price < 10"
```

## 📝 Следующий шаг

1. **Запустить краул:** `python crawler_hierarchical.py --games eft --excel`
2. **Проверить результаты:** открыть `kingboost_data.xlsx`
3. **Если селекторы не работают:** F12 на сайте, найти правильные селекторы, обновить в коде
4. **Масштабировать:** добавить другие игры и запустить полный краул
