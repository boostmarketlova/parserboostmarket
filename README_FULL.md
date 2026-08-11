# Kingboost Scraper — Полнофункциональный парсер калькулятора услуг

Парсер для сбора информации о услугах с kingboost.net:
- Названия услуг, категории, опции
- Видимые цены и расчётные коэффициенты
- Экспорт в JSON, CSV, SQLite
- Пакетная обработка с защитой от Cloudflare

## ⚡ Быстрый старт

### Установка
```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # Windows PowerShell
pip install -r requirements.txt
playwright install
```

### Запуск (одна страница)
```bash
python scrape_pantheon_fixed.py --url "https://kingboost.net/destiny-boost/raids/pantheon-carry/" --output pantheon.json
```

### Запуск (несколько страниц со всеми форматами)
```bash
python scrape_batch_with_storage.py --urls-file urls_example.txt --output results --all
```

---

## 📋 Опции парсера

### Основной парсер (`scrape_pantheon_fixed.py`)
```bash
python scrape_pantheon_fixed.py \
  --url https://kingboost.net/destiny-boost/raids/pantheon-carry/ \
  --output pantheon.json \
  --no-headless  # показать браузер (по умолчанию headless)
```

### Пакетный парсер (`scrape_batch_with_storage.py`)
```bash
python scrape_batch_with_storage.py \
  --urls-file urls.txt \                    # файл со списком URL (один на строку)
  --output results \                        # префикс файла результатов
  --all \                                   # экспорт во все форматы
  --delay 2.5 \                             # задержка между запросами (сек)
  --headless                                # режим (по умолчанию headless)
```

---

## 📁 Выходные форматы

### JSON Lines (`results.jsonl`)
Одна услуга на строку. Удобно для обработки в Python, jq, другие инструменты:
```json
{"service_url": "https://...", "option_groups": [...], "error": null}
{"service_url": "https://...", "option_groups": [...], "error": null}
```

Чтение:
```bash
cat results.jsonl | jq '.option_groups[0].items[0]'
```

### CSV (`results.csv`)
Таблица с полями: service_url, collected_at, group_title, option_label, option_price, ...

Открыть в Excel/Google Sheets для анализа цен и опций.

### SQLite (`results.db`)
Реляционная база данных:
- `services` (url, collected_at, error)
- `option_groups` (service_id, group_title, group_type)
- `options` (group_id, option_label, option_type, visible_price_text, calculated_price_amount)

Запросы:
```bash
sqlite3 results.db "SELECT * FROM options WHERE visible_price_text LIKE '%€%'"
sqlite3 results.db "SELECT COUNT(*) FROM options WHERE visible_price_text = 'FREE'"
```

---

## 🛡️ Обход Cloudflare

Парсер работает с Cloudflare-защищённым сайтом благодаря:
- Использованию реального Chromium браузера
- Правильному User-Agent
- Имитации человеческого поведения (задержки, паузы)

**Для массового парсинга:**
- ✅ Увеличивайте `--delay` (рекомендуется 2-5 сек между запросами)
- ✅ Распределяйте запросы по времени
- ✅ Для 1000+ запросов используйте прокси (Bright Data, ScraperAPI)

---

## 📊 Структура JSON результата

```json
{
  "service_url": "https://kingboost.net/destiny-boost/raids/pantheon-carry/",
  "collected_at": "2026-08-11T12:34:56.789Z",
  "option_groups": [
    {
      "id": "group_0",
      "title": "COMPLETION METHOD",
      "type": "radio",
      "items": [
        {
          "id": "cb-109152-242595",
          "label": "Recovery (Piloted)",
          "visible_price_text": "FREE",
          "calculated_price": {"amount": 0.0, "prefix": "+"},
          "type": "radio",
          "default": true
        },
        {
          "id": "cb-109152-242596",
          "label": "Sherpa (Selfplay)",
          "visible_price_text": "€2.90",
          "calculated_price": {"amount": 50.0, "prefix": "%"},
          "type": "radio",
          "default": false
        }
      ]
    },
    ...
  ],
  "interactions": [],
  "xhr_responses": [],
  "error": null
}
```

---

## 🚀 Примеры использования

### Пример 1: Скрейп одной услуги
```bash
python scrape_pantheon_fixed.py \
  --url "https://kingboost.net/destiny-boost/raids/pantheon-carry/" \
  --output pantheon.json
```

### Пример 2: Скрейп 3 услуг в JSON Lines
```bash
python scrape_batch_with_storage.py \
  --urls "https://kingboost.net/destiny-boost/raids/pantheon-carry/" \
         "https://kingboost.net/destiny-boost/dungeons-destiny-2/" \
         "https://kingboost.net/destiny-boost/trials-of-osiris/" \
  --output d2_services \
  --json-lines \
  --delay 2.5
```

### Пример 3: Скрейп со списка + экспорт в SQL
```bash
# Создай urls.txt с одним URL на строку
python scrape_batch_with_storage.py \
  --urls-file urls.txt \
  --output services_data \
  --sqlite \
  --delay 3.0

# Проверь результаты
sqlite3 services_data.db "SELECT group_title, COUNT(*) FROM option_groups GROUP BY group_title"
```

---

## 📝 Требования

- Python 3.8+
- Playwright
- Windows/macOS/Linux

## ⚖️ Примечание

Парсер используется исключительно в образовательных целях. Используйте его ответственно и в соответствии с условиями обслуживания сайта.
