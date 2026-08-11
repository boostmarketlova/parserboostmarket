# 🏗️ Kingboost Hierarchical Crawler

Полнофункциональный парсер с многоуровневой иерархией:
- **Игры** (EFT, D2, Tarkov...)
- **Категории** (для каждой игры)
- **Услуги** (с пагинацией/lazy loading)
- **Калькуляторы** (все опции, цены, зависимости)

**Экспорт:** JSON (raw) + Excel (иерархированный с нумерацией)

---

## ⚙️ Установка

```bash
pip install -r requirements.txt
playwright install
```

---

## 🚀 Использование

### 1️⃣ Полный краул (все игры)
```bash
python crawler_hierarchical.py --output kingboost_full --all
```

Создаст:
- `kingboost_full.json` — raw данные с полной иерархией
- `kingboost_full.xlsx` — Excel с красивым форматированием

### 2️⃣ Краул конкретных игр
```bash
python crawler_hierarchical.py --games eft d2 --output eft_d2_data --all
```

### 3️⃣ Только Excel экспорт
```bash
python crawler_hierarchical.py --output data --excel
```

### 4️⃣ С кастомной задержкой (для Cloudflare)
```bash
python crawler_hierarchical.py --games eft --delay 3.5 --excel
```

---

## 📊 Excel структура

Файл `kingboost_full.xlsx` содержит одну таблицу со столбцами:

| Столбец | Описание | Пример |
|---------|---------|---------|
| **Game #** | Номер игры | 1 |
| **Game** | Название игры | EFT |
| **Category #** | Номер категории | 1.1, 1.2 |
| **Category** | Название категории | Currencies |
| **Service #** | Номер услуги | 1.1.1, 1.1.2 |
| **Service** | Название услуги | Roubles Farm Service |
| **Price** | Базовая цена | €8.49 |
| **Calculator Group #** | Номер группы опций | 1.1.1.1 |
| **Group Name** | Имя группы | DIFFICULTY |
| **Group Type** | Тип (radio/checkbox) | radio |
| **Option #** | Номер опции | 1.1.1.1.1 |
| **Option Name** | Название опции | PvP |
| **Option Price** | Видимая цена опции | €5.49 |
| **Option Type** | Тип (radio/checkbox) | radio |
| **Is Default** | Выбрана ли по умолчанию | Yes / No |

### Пример структуры (Excel):
```
1     EFT      1.1   Currencies  1.1.1   Roubles Farm   €8.49  1.1.1.1  DIFFICULTY  radio  1.1.1.1.1  PvP    €5.49    radio  Yes
1     EFT      1.1   Currencies  1.1.1   Roubles Farm   €8.49  1.1.1.1  DIFFICULTY  radio  1.1.1.1.2  PvE    €8.40    radio  No
1     EFT      1.1   Currencies  1.1.2   Bitcoins Farm  €12.99 1.1.2.1  DIFFICULTY  radio  1.1.2.1.1  PvP    €10.00   radio  Yes
2     D2       2.1   Raids       2.1.1   Pantheon Carry €5.70  2.1.1.1  METHOD      radio  2.1.1.1.1  Piloted FREE     radio  Yes
```

**Преимущества структуры:**
- ✅ Одна таблица, все данные
- ✅ Номерация сквозная на каждом уровне
- ✅ Нумерация видна и в JSON
- ✅ Легко фильтровать в Excel (Ctrl+F по номеру игры/категории)
- ✅ Быстрое копирование в другие приложения

---

## 📋 JSON структура (raw data)

Файл `kingboost_full.json`:
```json
{
  "crawled_at": "2026-08-11T12:34:56Z",
  "games": [
    {
      "number": 1,
      "name": "EFT",
      "slug": "eft",
      "url": "https://kingboost.net/eft/",
      "categories": [
        {
          "number": "1.1",
          "name": "Currencies",
          "url": "https://kingboost.net/eft/eft-currencies/",
          "services": [
            {
              "number": "1.1.1",
              "name": "Roubles Farm Service | CHEAPEST",
              "url": "https://kingboost.net/eft/eft-currencies/roubles-farm-service/",
              "price": "€8.49",
              "image": "...",
              "calculator": {
                "url": "...",
                "option_groups": [
                  {
                    "title": "DIFFICULTY",
                    "type": "radio",
                    "items": [
                      {
                        "label": "PvP",
                        "visible_price": "€5.49",
                        "calculated_price_amount": 50.0,
                        "calculated_price_prefix": "%",
                        "default": true
                      },
                      {
                        "label": "PvE",
                        "visible_price": "€8.40",
                        "calculated_price_amount": 0.0,
                        "calculated_price_prefix": "+",
                        "default": false
                      }
                    ]
                  }
                ],
                "error": null
              }
            }
          ]
        }
      ]
    }
  ]
}
```

---

## 🔧 Опции скрипта

```bash
python crawler_hierarchical.py [OPTIONS]
```

| Опция | Описание | Пример |
|-------|---------|---------|
| `--games GAME1 GAME2` | Краул конкретных игр | `--games eft d2` |
| `--output NAME` | Префикс файлов результатов | `--output my_data` |
| `--headless` | Запуск без GUI браузера (default) | - |
| `--delay N` | Задержка между запросами (сек) | `--delay 2.5` |
| `--json` | Экспорт только JSON | - |
| `--excel` | Экспорт только Excel | - |
| `--all` | Оба формата (default) | - |

---

## 🎯 Примеры использования

### Пример 1: Полный краул всех игр (+ Excel)
```bash
python crawler_hierarchical.py --output full_kingboost --all
```
⏱️ Может занять 10-20 минут в зависимости от количества услуг

**Результат:**
- `full_kingboost.json` — 50-200 MB JSON
- `full_kingboost.xlsx` — 5-20 MB Excel (тысячи строк)

### Пример 2: Быстрый краул одной игры
```bash
python crawler_hierarchical.py --games eft --delay 2.0 --excel
```
⏱️ ~5-10 минут для EFT

**Результат:**
- `kingboost_data.xlsx` — 500-1000 строк

### Пример 3: Краул 2 игр с большой задержкой (Cloudflare)
```bash
python crawler_hierarchical.py --games eft d2 --delay 4.0 --output games_data --excel
```
⏱️ ~15-20 минут

---

## 📈 Как анализировать результаты в Excel

### Фильтрация
1. Выделить заголовок (Ctrl+A или кликнуть на строку 1)
2. Data → AutoFilter
3. Кликнуть на стрелку в нужном столбце
4. Выбрать нужные значения

**Пример:** Отфильтровать только услуги игры 1 (EFT)

### Поиск
- Ctrl+F → "1.1.2" → найти услугу 1.1.2
- Ctrl+F → "1.1.1.1.1" → найти опцию 1.1.1.1.1

### Сортировка
- Выделить столбец "Option Price"
- Data → Sort A-Z для сортировки от дешевых к дорогим

### Сводка
Для анализа в другом приложении (R, Python pandas и т.д.):
```python
import pandas as pd
df = pd.read_excel('kingboost_data.xlsx')
# Средняя цена по категориям
df.groupby('Category')['Price'].mean()
# Количество услуг
df.groupby('Game')['Service #'].nunique()
```

---

## 🛡️ Обход Cloudflare

Краулер автоматически:
- ✅ Использует реальный Chromium браузер
- ✅ Имитирует задержку скроллинга (lazy loading)
- ✅ Добавляет случайные задержки между страницами

**Для большого количества страниц:**
- Увеличьте `--delay` до 3-5 сек
- Распределите краул по времени (несколько запусков)
- При необходимости используйте прокси

---

## 🐛 Отладка

### Скрипт зависает на категориях
- Проверьте селекторы для категорий (могут отличаться на разных игр)
- Увеличьте timeout: отредактируйте `timeout=30000` в коде

### Услуги не найдены
- Селектор для услуг может отличаться
- Проверьте HTML страницы (F12 → Elements)
- Обновите селекторы в коде

### Калькулятор не парсится
- Проверьте наличие `div#productOptions` (F12)
- Может быть другой селектор для этого сайта

---

## 📝 Требования

- Python 3.8+
- Playwright (браузер Chromium)
- openpyxl (для Excel)

---

## 🚀 Следующие шаги

1. **Запустить краул одной игры:** `python crawler_hierarchical.py --games eft --excel`
2. **Открыть Excel**, проверить структуру
3. **Если нужны доп. данные**, отредактировать селекторы в коде
4. **Масштабировать:** запустить полный краул всех игр

---

**Вопросы или проблемы?** Отредактируйте селекторы в `crawler_hierarchical.py` согласно реальной HTML структуре сайта.
