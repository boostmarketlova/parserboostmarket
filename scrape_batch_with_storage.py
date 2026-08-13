#!/usr/bin/env python3
"""
Kingboost Batch Scraper with CSV and SQLite support
Processes multiple pages with delays, stores in JSON/CSV/SQLite
"""
import argparse
import json
import re
import time
import random
import sqlite3
import csv
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
from playwright.sync_api import sync_playwright

CURRENCY_RE = re.compile(r'([€$£])\s*([0-9,.]+)')

def parse_price(text):
    if not text:
        return None
    m = CURRENCY_RE.search(text)
    if not m:
        num = re.search(r'([0-9]+[.,]?[0-9]*)', text)
        if num:
            return {"currency": None, "amount": float(num.group(1).replace(',','.'))}
        return None
    cur = m.group(1)
    amt = float(m.group(2).replace(',','.'))
    return {"currency": cur, "amount": amt}


def scrape_single_page(page_obj, url: str) -> Dict[str, Any]:
    """Scrape a single service page"""
    results = {
        "service_url": url,
        "collected_at": datetime.utcnow().isoformat() + "Z",
        "option_groups": [],
        "interactions": [],
        "xhr_responses": [],
        "error": None
    }

    try:
        print(f"  Navigating to {url}...")
        page_obj.goto(url, wait_until="domcontentloaded", timeout=60000)
        
        # Wait for Cloudflare + JS
        time.sleep(2)
        
        try:
            page_obj.wait_for_load_state("networkidle", timeout=10000)
        except:
            pass

        # Wait for calculator
        try:
            page_obj.wait_for_selector("div#productOptions", timeout=15000)
        except Exception as e:
            results["error"] = f"Calculator not found: {e}"
            return results

        calc_root = page_obj.locator("div#productOptions")
        if calc_root.count() == 0:
            results["error"] = "productOptions not found"
            return results

        print(f"    ✓ Calculator loaded")

        # Extract option groups
        option_groups = calc_root.locator("div.form-group.option.option-container")
        print(f"    Found {option_groups.count()} option groups")

        for gi in range(option_groups.count()):
            og = option_groups.nth(gi)
            try:
                control_label = og.locator("div.control-label")
                group_title = ""
                if control_label.count() > 0:
                    tooltip_span = control_label.nth(0).locator("span[data-tooltip]")
                    if tooltip_span.count() > 0:
                        group_title = tooltip_span.nth(0).inner_text().strip().rstrip(":")
                    else:
                        first_span = control_label.nth(0).locator("span").nth(0)
                        if first_span.count() > 0:
                            group_title = first_span.inner_text().strip().rstrip(":")

                opt_type = og.get_attribute("data-option-type") or "unknown"

                items = []
                value_containers = og.locator("div.option-value-container")

                for oi in range(value_containers.count()):
                    val_cont = value_containers.nth(oi)
                    try:
                        inp = val_cont.locator("input[type='radio'], input[type='checkbox']")
                        if inp.count() == 0:
                            continue
                        inp = inp.nth(0)

                        inp_id = inp.get_attribute("id") or ""
                        inp_value = inp.get_attribute("value") or ""
                        inp_type = inp.get_attribute("type") or "unknown"
                        is_checked = inp.get_attribute("checked") is not None

                        label_elem = val_cont.locator(f"label[for='{inp_id}']")
                        if label_elem.count() == 0:
                            label_elem = val_cont.locator("label")

                        option_label = ""
                        price_text = None

                        if label_elem.count() > 0:
                            lab = label_elem.nth(0)
                            full_text = lab.inner_text().strip()
                            option_label = full_text

                            price_span = lab.locator("span.pric-option")
                            if price_span.count() > 0:
                                price_text = price_span.nth(0).inner_text().strip()
                                option_label = option_label.replace(price_text, "").replace("\n", " ").strip()

                        data_price = inp.get_attribute("data-price-num") or "0"
                        data_price_prefix = inp.get_attribute("data-price-prefix") or "+"

                        item = {
                            "id": inp_id,
                            "value": inp_value,
                            "type": inp_type,
                            "label": option_label,
                            "visible_price_text": price_text,
                            "calculated_price": {
                                "amount": float(data_price),
                                "prefix": data_price_prefix
                            },
                            "default": is_checked
                        }
                        items.append(item)

                    except Exception as e:
                        continue

                results["option_groups"].append({
                    "id": f"group_{gi}",
                    "title": group_title,
                    "type": opt_type,
                    "items": items
                })

            except Exception as e:
                continue

        print(f"    ✓ Extracted {len(results['option_groups'])} groups")

    except Exception as e:
        results["error"] = str(e)

    return results


def save_to_json_lines(results_list: List[Dict], output_path: str):
    """Save results to JSON Lines format (one JSON object per line)"""
    with open(output_path, 'w', encoding='utf-8') as f:
        for result in results_list:
            f.write(json.dumps(result, ensure_ascii=False) + '\n')
    print(f"✓ Saved to {output_path}")


def save_to_csv(results_list: List[Dict], output_path: str):
    """Save option groups to CSV format"""
    rows = []
    for result in results_list:
        service_url = result.get("service_url", "")
        collected_at = result.get("collected_at", "")
        error = result.get("error")
        
        if error:
            rows.append({
                "service_url": service_url,
                "collected_at": collected_at,
                "group_title": f"ERROR: {error}",
                "group_type": "error",
                "option_label": "",
                "option_price": "",
                "option_type": ""
            })
        else:
            for group in result.get("option_groups", []):
                group_title = group.get("title", "")
                group_type = group.get("type", "")
                
                if not group.get("items"):
                    rows.append({
                        "service_url": service_url,
                        "collected_at": collected_at,
                        "group_title": group_title,
                        "group_type": group_type,
                        "option_label": "(no items)",
                        "option_price": "",
                        "option_type": ""
                    })
                else:
                    for item in group.get("items", []):
                        rows.append({
                            "service_url": service_url,
                            "collected_at": collected_at,
                            "group_title": group_title,
                            "group_type": group_type,
                            "option_label": item.get("label", ""),
                            "option_price": item.get("visible_price_text", ""),
                            "option_type": item.get("type", "")
                        })

    if rows:
        with open(output_path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        print(f"✓ Saved to {output_path} ({len(rows)} rows)")


def save_to_xlsx(results_list: List[Dict], output_path: str):
    """Save option groups to a formatted Excel workbook."""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        print("openpyxl not installed. Install: pip install openpyxl")
        return

    rows = []
    for service_index, result in enumerate(results_list, 1):
        service_url = result.get("service_url", "")
        collected_at = result.get("collected_at", "")
        error = result.get("error")

        if error:
            rows.append([
                service_index, service_url, "", f"ERROR: {error}", "error",
                "", "", "", "", "", collected_at
            ])
            continue

        for group_index, group in enumerate(result.get("option_groups", []), 1):
            group_title = group.get("title", "")
            group_type = group.get("type", "")
            items = group.get("items", [])

            if not items:
                rows.append([
                    service_index, service_url, group_index, group_title, group_type,
                    "", "(no items)", "", "", "", collected_at
                ])
                continue

            for option_index, item in enumerate(items, 1):
                rows.append([
                    service_index,
                    service_url,
                    group_index,
                    group_title,
                    group_type,
                    option_index,
                    item.get("label", ""),
                    item.get("visible_price_text", ""),
                    item.get("type", ""),
                    "Yes" if item.get("default") else "No",
                    collected_at
                ])

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Services"

    headers = [
        "Service #", "Service URL", "Group #", "Group", "Group Type",
        "Option #", "Option", "Price", "Option Type", "Default", "Collected At"
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for row in rows:
        ws.append(row)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            max_length = max(max_length, len(str(cell.value or "")))
        ws.column_dimensions[column_letter].width = min(max_length + 2, 60)

    wb.save(output_path)
    print(f"âœ“ Saved to {output_path} ({len(rows)} rows)")


def init_sqlite(db_path: str):
    """Initialize SQLite database schema"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT UNIQUE NOT NULL,
            collected_at TEXT NOT NULL,
            error TEXT
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS option_groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_id INTEGER NOT NULL,
            group_title TEXT NOT NULL,
            group_type TEXT NOT NULL,
            FOREIGN KEY (service_id) REFERENCES services(id)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS options (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            option_label TEXT NOT NULL,
            option_type TEXT NOT NULL,
            visible_price_text TEXT,
            calculated_price_amount REAL,
            calculated_price_prefix TEXT,
            is_default INTEGER,
            FOREIGN KEY (group_id) REFERENCES option_groups(id)
        )
    ''')
    
    conn.commit()
    return conn


def save_to_sqlite(results_list: List[Dict], db_path: str):
    """Save results to SQLite database"""
    conn = init_sqlite(db_path)
    cursor = conn.cursor()
    
    for result in results_list:
        service_url = result.get("service_url", "")
        collected_at = result.get("collected_at", "")
        error = result.get("error")
        
        # Insert service
        try:
            cursor.execute(
                'INSERT OR REPLACE INTO services (url, collected_at, error) VALUES (?, ?, ?)',
                (service_url, collected_at, error)
            )
            service_id = cursor.lastrowid
            
            if not error:
                for group in result.get("option_groups", []):
                    group_title = group.get("title", "")
                    group_type = group.get("type", "")
                    
                    cursor.execute(
                        'INSERT INTO option_groups (service_id, group_title, group_type) VALUES (?, ?, ?)',
                        (service_id, group_title, group_type)
                    )
                    group_id = cursor.lastrowid
                    
                    for item in group.get("items", []):
                        calc_price = item.get("calculated_price", {})
                        cursor.execute(
                            '''INSERT INTO options 
                               (group_id, option_label, option_type, visible_price_text, 
                                calculated_price_amount, calculated_price_prefix, is_default)
                               VALUES (?, ?, ?, ?, ?, ?, ?)''',
                            (
                                group_id,
                                item.get("label", ""),
                                item.get("type", ""),
                                item.get("visible_price_text", ""),
                                calc_price.get("amount", 0),
                                calc_price.get("prefix", "+"),
                                1 if item.get("default") else 0
                            )
                        )
        except sqlite3.IntegrityError:
            # URL already exists, skip or update
            pass
    
    conn.commit()
    conn.close()
    print(f"✓ Saved to {db_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Batch scraper for Kingboost service pages with CSV and SQLite export"
    )
    parser.add_argument("--urls", nargs='+', help="URLs to scrape (space-separated)")
    parser.add_argument("--urls-file", help="File with URLs (one per line)")
    parser.add_argument("--output", default="results", help="Output filename prefix (no extension)")
    parser.add_argument("--headless", action="store_true", default=True, help="Run headless")
    parser.add_argument("--delay", type=float, default=2.0, help="Delay between requests (seconds)")
    parser.add_argument("--json-lines", action="store_true", help="Export to JSON Lines")
    parser.add_argument("--csv", action="store_true", help="Export to CSV")
    parser.add_argument("--xlsx", action="store_true", help="Export to Excel XLSX")
    parser.add_argument("--sqlite", action="store_true", help="Export to SQLite")
    parser.add_argument("--all", action="store_true", help="Export to all formats")
    
    args = parser.parse_args()

    # Collect URLs
    urls = []
    if args.urls:
        urls.extend(args.urls)
    if args.urls_file:
        with open(args.urls_file, 'r') as f:
            urls.extend([line.strip() for line in f if line.strip()])
    
    if not urls:
        print("ERROR: No URLs provided. Use --urls or --urls-file")
        return

    print(f"Scraping {len(urls)} pages...")

    all_results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless)
        
        for i, url in enumerate(urls, 1):
            print(f"\n[{i}/{len(urls)}]")
            
            context = browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36'
            )
            page = context.new_page()
            
            result = scrape_single_page(page, url)
            all_results.append(result)
            
            context.close()
            
            if i < len(urls):
                delay = args.delay + random.uniform(-0.5, 0.5)
                print(f"  Waiting {delay:.1f}s before next request...")
                time.sleep(delay)

        browser.close()

    # Export results
    print(f"\n✓ Scraped {len(urls)} pages")
    
    export_all = args.all or (not args.json_lines and not args.csv and not args.xlsx and not args.sqlite)
    
    if args.json_lines or export_all:
        save_to_json_lines(all_results, f"{args.output}.jsonl")
    if args.csv or export_all:
        save_to_csv(all_results, f"{args.output}.csv")
    if args.xlsx or export_all:
        save_to_xlsx(all_results, f"{args.output}.xlsx")
    if args.sqlite or export_all:
        save_to_sqlite(all_results, f"{args.output}.db")

    print("\n✓ Done!")


if __name__ == "__main__":
    main()
