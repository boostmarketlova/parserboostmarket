# 📁 Kingboost Scrapers — Справочник

## 📋 Скрипты (от простого к сложному)

### 🎯 РЕКОМЕНДУЕМЫЙ ВАРИАНТ (начните отсюда!)

#### **`crawler_hierarchical.py`** ⭐ ГЛАВНЫЙ СКРИПТ
**Назначение:** Полный многоуровневый краул: игры → категории → услуги → калькуляторы

**Команды:**
```bash
# Быстрый старт (только EFT, ~10 мин)
python crawler_hierarchical.py --games eft --excel

# Полный краул всех игр (~30 мин)
python crawler_hierarchical.py --all

# Несколько игр с задержкой
python crawler_hierarchical.py --games eft d2 --delay 3.0 --excel
```

**Выход:**
- `kingboost_data.json` — raw иерархические данные
- `kingboost_data.xlsx` — красивая таблица с нумерацией

**Особенности:**
- ✅ Нумерация на каждом уровне (1, 1.1, 1.1.1, 1.1.1.1...)
- ✅ Lazy-loading обработка (скроллит до загрузки всех услуг)
- ✅ Красивый Excel с замороженным заголовком
- ✅ Автоматическая ширина столбцов
- ✅ Защита от Cloudflare (User-Agent + задержки)

---

### 📊 ВСПОМОГАТЕЛЬНЫЕ СКРИПТЫ

#### **`scrape_pantheon_fixed.py`** (одна услуга)
**Назначение:** Парсить ОДНУ услугу и её калькулятор

**Команда:**
```bash
python scrape_pantheon_fixed.py --url "https://kingboost.net/eft/eft-currencies/roubles-farm-service/" --output result.json
```

**Выход:** `result.json` с калькулятором услуги

**Когда использовать:**
- Тестирование селекторов
- Парсинг одной конкретной услуги

---

#### **`scrape_batch_with_storage.py`** (несколько услуг)
**Назначение:** Парсить список услуг (без иерархии игра/категория)

**Команда:**
```bash
python scrape_batch_with_storage.py --urls-file urls.txt --output results --all
```

**Выход:**
- `results.jsonl` — JSON Lines
- `results.csv` — CSV таблица
- `results.db` — SQLite БД

**Когда использовать:**
- Когда у вас уже есть список URL услуг
- Нужен CSV/SQLite формат

---

#### **`quickstart.py`** (быстрый старт)
**Назначение:** Автоматический запуск краула EFT с проверкой зависимостей

**Команда:**
```bash
python quickstart.py
```

**Что делает:**
1. Проверяет Python версию
2. Устанавливает зависимости
3. Запускает краул EFT
4. Сохраняет в Excel

---

## 📚 Документация

| Файл | Описание |
|------|---------|
| **README_HIERARCHICAL.md** | Полное руководство по `crawler_hierarchical.py` |
| **ARCHITECTURE.md** | Техническая архитектура, нумерация, селекторы |
| **README_FULL.md** | Старая документация (для одиночного парсера + batch) |
| **SCRIPTS.md** | Этот файл |

---

## 🚀 Сценарии использования

### Сценарий 1: "Хочу Excel со всеми услугами EFT"
```bash
python quickstart.py
# или
python crawler_hierarchical.py --games eft --excel
```
⏱️ ~10 минут → `kingboost_data.xlsx`

---

### Сценарий 2: "Мне нужны все данные всех игр"
```bash
python crawler_hierarchical.py --all
```
⏱️ ~30 минут → `kingboost_data.xlsx` (10 000+ строк)

---

### Сценарий 3: "Хочу парсить только услуги, уже знаю URL"
```bash
# Создай файл urls.txt с одним URL на строку
python scrape_batch_with_storage.py --urls-file urls.txt --all
```
⏱️ Зависит от количества → `results.xlsx` + `results.db`

---

### Сценарий 4: "Нужна одна услуга для теста"
```bash
python scrape_pantheon_fixed.py --url "https://..." --output test.json
```
⏱️ ~1 минута → `test.json`

---

## ⚙️ Установка и подготовка

```bash
# 1. Установить зависимости
pip install -r requirements.txt

# 2. Установить браузер
playwright install

# 3. Запустить краул
python crawler_hierarchical.py --games eft --excel
```

---

## 📊 Формат выходных данных

### JSON (hierarchical)
```json
{
  "games": [
    {
      "number": 1,
      "name": "EFT",
      "categories": [
        {
          "number": "1.1",
          "name": "Currencies",
          "services": [
            {
              "number": "1.1.1",
              "name": "Roubles Farm",
              "price": "€8.49",
              "calculator": {
                "option_groups": [...]
              }
            }
          ]
        }
      ]
    }
  ]
}
```

### Excel (tabular)
```
Game # | Game | Category # | Category | Service # | Service | Price | Group # | Group | Option # | Option | Price | ...
1      | EFT  | 1.1        | Currency | 1.1.1     | Roubles | €8.49 | 1.1.1.1 | DIFF  | 1.1.1.1.1| PvP    | €5.49 | ...
1      | EFT  | 1.1        | Currency | 1.1.1     | Roubles | €8.49 | 1.1.1.1 | DIFF  | 1.1.1.1.2| PvE    | €8.40 | ...
```

---

## 🔧 Тонкая настройка

### Увеличить задержку для Cloudflare
```bash
python crawler_hierarchical.py --delay 5.0 --games eft
```

### Скрыть браузер
```bash
python crawler_hierarchical.py --headless --games eft
```

### Экспортировать только JSON
```bash
python crawler_hierarchical.py --games eft --json
```

---

## 🐛 Решение проблем

### "productOptions не найден"
- Может быть блокировка Cloudflare
- **Решение:** Увеличьте `--delay` до 3-5 сек

### "0 услуг найдено"
- Селектор для услуг неверный
- **Решение:** Откройте F12 на сайте, найдите правильный селектор, отредактируйте в коде

### "Categories not found"
- Селектор для категорий неверный
- **Решение:** Аналогично выше

### Скрипт зависает
- Увеличьте timeout или `--delay`
- Проверьте интернет-соединение

---

## 🎯 Рекомендуемый workflow

1. **Быстрый тест:**
   ```bash
   python quickstart.py
   ```

2. **Проверка результатов:**
   - Откройте `eft_data.xlsx`
   - Проверьте структуру и количество услуг

3. **Полный краул:**
   ```bash
   python crawler_hierarchical.py --all
   ```

4. **Анализ в Excel:**
   - Используйте AutoFilter (Data → AutoFilter)
   - Сортируйте по цене/названию
   - Копируйте нужные данные в другие приложения

---

## 📈 Масштабирование

**Для production использования:**
1. Добавьте retry логику (для неудачных URL)
2. Добавьте логирование в файл
3. Используйте прокси для >1000 запросов
4. Кэшируйте результаты (не парсить одну URL дважды)
5. Запускайте ночью (меньше нагрузка на сервер)

---

## 💾 Требования

- **Python:** 3.8+
- **Зависимости:** playwright, openpyxl
- **ОС:** Windows/macOS/Linux
- **Интернет:** обязателен (Cloudflare требует реальный браузер)

---

## ✨ Что дальше?

1. Запустите `python quickstart.py`
2. Проверьте результаты в Excel
3. Если нужны доп. игры/категории, добавьте в `--games`
4. Для production: добавьте логирование и retry логику

**Вопросы?** Отредактируйте селекторы в коде согласно реальной HTML структуре.
