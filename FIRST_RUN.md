# 🎯 ПЕРВЫЙ ЗАПУСК — Пошаговое руководство

## ✅ Шаг 1: Проверка окружения (30 сек)

```powershell
# PowerShell (Windows)
python --version        # Должно быть Python 3.8+
pip --version           # Должно быть pip 20+
cd c:\Users\User\Desktop\boost
```

**Результат:** Оба команда должны показать версию

---

## ✅ Шаг 2: Установка зависимостей (2-3 мин)

```powershell
# Установить playwright и openpyxl
pip install -r requirements.txt

# Установить Chromium браузер
playwright install chromium
```

**Результат:** "Successfully installed" сообщения

---

## ✅ Шаг 3: Быстрый тест (10 мин)

**Вариант A: Автоматический (РЕКОМЕНДУЕМЫЙ)**
```powershell
python quickstart.py
```

**Вариант B: Ручной**
```powershell
# Запустить краул игры EFT
python crawler_hierarchical.py --games eft --excel
```

**Что происходит:**
1. Открывается браузер (может быть в фоне)
2. Краулер заходит на https://kingboost.net/eft/
3. Парсит категории
4. Для каждой категории парсит услуги
5. Для каждой услуги парсит калькулятор
6. Сохраняет результаты в Excel

**Результат:** Файлы `eft_data.json` и `eft_data.xlsx` в папке boost

---

## ✅ Шаг 4: Проверка результатов (2 мин)

```powershell
# Проверить размер файла
ls -la eft_data.xlsx

# Открыть в Excel
eft_data.xlsx
```

**Что проверить в Excel:**
- ✅ Есть ли данные (не пусто)
- ✅ Нумерация видна (1, 1.1, 1.1.1...)
- ✅ Столбцы: Game # → Is Default
- ✅ Примеры услуг: "Roubles Farm", "Bitcoins Farm"

**Пример данных:**
```
1  EFT  1.1  Currencies  1.1.1  Roubles Farm  €8.49  1.1.1.1  DIFFICULTY  ...
```

---

## ✅ Шаг 5: Полный краул (опционально, ~30 мин)

Если результаты выглядят хорошо, запустить краул всех игр:

```powershell
# Полный краул (все игры, все категории)
python crawler_hierarchical.py --all
```

Результат: файлы `kingboost_data.json` и `kingboost_data.xlsx`

---

## 🚨 Если что-то пошло не так

### Проблема: "Python не найден"
```
Python was not found; run without arguments to install from the Microsoft Store
```

**Решение:**
```powershell
# Попробуйте python3
python3 --version
python3 -m pip install -r requirements.txt
python3 crawler_hierarchical.py --games eft
```

---

### Проблема: "playwright install не работает"
```
Host system is missing dependencies
```

**Решение:** Это обычно warning, скрипт всё равно работает. Просто запустите краул:
```powershell
python crawler_hierarchical.py --games eft --excel
```

---

### Проблема: "0 категорий найдено"
Селектор для категорий неверный.

**Решение:**
1. Откройте браузер: https://kingboost.net/eft/
2. Нажмите F12 (DevTools)
3. Найдите вкладки категорий (Currencies, Raids, etc)
4. Правой кнопкой → Inspect → скопируйте класс/селектор
5. Отредактируйте в файле `crawler_hierarchical.py` строку ~145:
   ```python
   tab_selectors = [
       "YOUR_SELECTOR_HERE",  # ← добавьте новый селектор
       "a.nav-link",
       ...
   ]
   ```
6. Запустите заново

---

### Проблема: "0 услуг найдено"
Селектор для услуг неверный.

**Решение:** Аналогично выше, но редактируйте строку ~188 (service selectors)

---

### Проблема: "Timeout после 30000ms"
Cloudflare блокирует или интернет медленный.

**Решение:**
```powershell
# Увеличьте задержку
python crawler_hierarchical.py --games eft --delay 5.0 --excel
```

---

### Проблема: "productOptions не найден"
Калькулятор не загрузился.

**Решение:**
```powershell
# Увеличьте задержку перед парсингом калькулятора
# Отредактируйте строку ~248 в coде, измените timeout с 15000 на 30000
# Запустите заново
```

---

## 📊 Проверка результатов

### Откройте Excel и проверьте:

**Первая строка (заголовок):**
```
Game # | Game | Category # | Category | Service # | Service | Price | ...
```

**Вторая строка (данные):**
```
1 | EFT | 1.1 | Currencies | 1.1.1 | Roubles Farm Service | €8.49 | ...
```

**Смотрите вниз:**
- Видны ли разные услуги (1.1.1, 1.1.2, 1.1.3...)?
- Видны ли опции калькулятора?
- Есть ли цены?

---

## 📈 Если всё работает!

### Используйте в Excel:

**1. Фильтрация (Ctrl+A, Data → AutoFilter)**
```
Кликните на стрелку в "Category" → выберите только "1.1"
→ увидите только услуги категории Currencies
```

**2. Поиск (Ctrl+F)**
```
Ищите по номерам: "1.1.1", "1.1.1.1.1"
Ищите по названиям: "Roubles", "PvP"
```

**3. Сортировка (выделить столбец, Data → Sort)**
```
Сортируйте по Price от дешевых к дорогим
```

---

## 🎯 Следующие шаги

### Если скрипт работает:
1. ✅ Запустите полный краул: `python crawler_hierarchical.py --all`
2. ✅ Экспортируйте результаты в Excel
3. ✅ Используйте данные для анализа/отчётов

### Если есть проблемы:
1. ⚠️ Проверьте селекторы (F12 на сайте)
2. ⚠️ Обновите селекторы в коде
3. ⚠️ Запустите заново с `--delay 4.0`

### Для production:
1. 🔧 Добавьте логирование (сохранять логи в файл)
2. 🔧 Добавьте retry логику (повторять при ошибке)
3. 🔧 Используйте прокси (для 1000+ запросов)
4. 🔧 Кэшируйте результаты

---

## 📚 Документация

| Файл | Для чего |
|------|---------|
| `README_HIERARCHICAL.md` | Полное руководство |
| `ARCHITECTURE.md` | Техническая архитектура |
| `SCRIPTS_GUIDE.md` | Справочник всех скриптов |
| `FIRST_RUN.md` | Этот файл |

---

## 💡 Советы

✅ **Первый запуск:** используйте `quickstart.py` (автоматическая проверка зависимостей)

✅ **Cloudflare:** если блокирует, увеличьте `--delay` на 1-2 сек

✅ **Excel анализ:** используйте AutoFilter + Pivot Tables для сводок

✅ **Масштабирование:** запускайте краул ночью, используйте задачи (Task Scheduler)

✅ **Debugging:** смотрите на HTML страницы (F12 → Elements) и обновляйте селекторы

---

## ✨ Готово!

Вы всё поняли. Запустите:
```powershell
python quickstart.py
```

И дождитесь результатов! 🚀
