#!/usr/bin/env python3
"""
Быстрый старт: краул одной игры (EFT) и сохранение в Excel
Запуск: python quickstart.py
"""

import subprocess
import sys
from pathlib import Path

print("""
╔══════════════════════════════════════════════════════════════╗
║         Kingboost Hierarchical Crawler - Quick Start         ║
╚══════════════════════════════════════════════════════════════╝

Этот скрипт:
1. Проверит зависимости
2. Запустит краул игры EFT
3. Сохранит результаты в Excel

⏱️  Примерное время: 5-10 минут
""")

# Check Python version
if sys.version_info < (3, 8):
    print("❌ Требуется Python 3.8+")
    sys.exit(1)

print("✓ Python версия OK")

# Install requirements
print("\n📦 Проверка зависимостей...")
try:
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt"],
        check=True
    )
    print("✓ Зависимости установлены")
except:
    print("⚠️  Ошибка при установке зависимостей")

# Run crawler
print("\n🚀 Запуск краула EFT...")
print("=" * 60)

try:
    subprocess.run(
        [
            sys.executable,
            "crawler_hierarchical.py",
            "--games", "eft",
            "--output", "eft_data",
            "--delay", "2.5",
            "--excel"
        ],
        check=True
    )
    
    print("=" * 60)
    print("\n✅ Краул завершен!")
    print("\n📊 Результаты:")
    print(f"  • JSON: eft_data.json")
    print(f"  • Excel: eft_data.xlsx")
    
    print("\n📝 Следующие шаги:")
    print(f"  1. Откройте eft_data.xlsx в Excel")
    print(f"  2. Проверьте структуру данных")
    print(f"  3. Запустите полный краул: python crawler_hierarchical.py --all")
    
except Exception as e:
    print(f"\n❌ Ошибка: {e}")
    sys.exit(1)
