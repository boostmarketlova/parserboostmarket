#!/usr/bin/env python3
"""
Hierarchical Kingboost Crawler
Collects: Games → Categories → Services → Calculator Options
Exports: Excel with full hierarchy and numbering
"""
import argparse
import json
import re
import time
import random
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from playwright.sync_api import sync_playwright, Page, Browser
from urllib.parse import urljoin, urlparse

CURRENCY_RE = re.compile(r'([€$£])\s*([0-9,.]+)')
USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36'


def parse_price(text: str) -> Optional[Dict]:
    """Extract currency and amount from price text"""
    if not text:
        return None
    m = CURRENCY_RE.search(text)
    if not m:
        return None
    return {
        "currency": m.group(1),
        "amount": float(m.group(2).replace(',', '.'))
    }


class KingboostCrawler:
    def __init__(self, headless: bool = True, delay: float = 2.0):
        self.headless = headless
        self.delay = delay
        self.playwright = None
        self.browser = None
        self.data = {
            "crawled_at": datetime.utcnow().isoformat() + "Z",
            "games": []
        }

    def start(self):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=self.headless)

    def stop(self):
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    def new_page(self) -> Page:
        context = self.browser.new_context(user_agent=USER_AGENT)
        return context.new_page()

    def _wait_delay(self):
        delay = self.delay + random.uniform(-0.5, 0.5)
        time.sleep(delay)

    def scrape_games_index(self, base_url: str = "https://kingboost.net/") -> List[Dict]:
        """Scrape list of games from main page"""
        print(f"📍 Scraping games index from {base_url}")
        page = self.new_page()
        
        try:
            page.goto(base_url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(2)
            
            # Wait for game links
            try:
                page.wait_for_selector("a[href*='kingboost.net/']", timeout=10000)
            except:
                pass
            
            # Extract games from navigation/menu
            games = []
            
            # Look for game links in the page - adjust selectors as needed
            game_links = page.locator("a[href^='/']").all()
            
            found_games = set()
            for link in game_links:
                try:
                    href = link.get_attribute("href")
                    if not href or href.startswith("/#"):
                        continue
                    
                    # Extract game slug from URL (e.g., /eft/, /d2/, etc.)
                    parts = href.strip("/").split("/")
                    if parts and len(parts) > 0 and len(parts[0]) <= 5:
                        game_slug = parts[0]
                        if game_slug not in found_games and game_slug not in ["", "boost"]:
                            found_games.add(game_slug)
                except:
                    continue
            
            for game_slug in sorted(found_games):
                game_url = f"{base_url}{game_slug}/"
                games.append({
                    "slug": game_slug,
                    "url": game_url,
                    "name": game_slug.upper()
                })
            
            print(f"  ✓ Found {len(games)} games")
            return games
            
        except Exception as e:
            print(f"  ✗ Error: {e}")
            return []
        finally:
            page.close()

    def scrape_categories(self, game_url: str) -> List[Dict]:
        """Scrape categories for a game"""
        print(f"  📁 Scraping categories from {game_url}")
        page = self.new_page()
        
        try:
            page.goto(game_url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(2)
            
            categories = []
            
            # Try to find category tabs/buttons - adjust based on actual HTML
            # Common selectors: .nav-tabs, .category-nav, [role="tab"], etc.
            tab_selectors = [
                "a.nav-link",
                "button.nav-link",
                ".category-nav a",
                "[role='tab']",
                ".category-tabs a"
            ]
            
            for selector in tab_selectors:
                tabs = page.locator(selector).all()
                if tabs:
                    for tab in tabs:
                        try:
                            cat_name = tab.inner_text().strip()
                            cat_url = tab.get_attribute("href")
                            
                            if cat_name and cat_url and not cat_url.startswith("#"):
                                full_url = urljoin(game_url, cat_url)
                                if full_url not in [c["url"] for c in categories]:
                                    categories.append({
                                        "name": cat_name,
                                        "url": full_url
                                    })
                        except:
                            continue
                    break
            
            # If no tabs found, look for services directly
            if not categories:
                print(f"    → No category tabs, treating page as single category")
                categories = [{
                    "name": "Main",
                    "url": game_url
                }]
            
            print(f"    ✓ Found {len(categories)} categories")
            return categories
            
        except Exception as e:
            print(f"    ✗ Error: {e}")
            return []
        finally:
            page.close()

    def scrape_services(self, category_url: str, max_load: int = 50) -> List[Dict]:
        """Scrape services with pagination/lazy loading"""
        print(f"    🛒 Scraping services from {category_url}")
        page = self.new_page()
        
        try:
            page.goto(category_url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(2)
            
            services = []
            loaded_count = 0
            
            # Scroll and wait for lazy loading
            for scroll_attempt in range(10):
                # Get current service cards
                service_cards = page.locator("div.services-item, div.service-card, div.product-card").all()
                
                if len(service_cards) >= max_load or scroll_attempt >= 9:
                    break
                
                # Scroll down
                page.evaluate("window.scrollBy(0, window.innerHeight)")
                time.sleep(1)
                
                print(f"      Scroll {scroll_attempt + 1}: {len(service_cards)} services loaded")
            
            # Extract service info
            service_cards = page.locator("div.services-item, div.service-card, div.product-card, [data-service-id]").all()
            
            for card in service_cards:
                try:
                    # Try different selectors for service link
                    service_link = None
                    price_text = None
                    image_url = None
                    
                    # Link
                    link_elem = card.locator("a").first
                    if link_elem and link_elem.count() > 0:
                        href = link_elem.get_attribute("href")
                        if href:
                            service_link = urljoin(category_url, href)
                    
                    # Title
                    title_elem = card.locator("h2, h3, h4, .service-title, .product-title").first
                    service_name = title_elem.inner_text().strip() if title_elem and title_elem.count() > 0 else ""
                    
                    # Price
                    price_elem = card.locator(".price, .product-price, [data-price]").first
                    if price_elem and price_elem.count() > 0:
                        price_text = price_elem.inner_text().strip()
                    
                    # Image
                    img_elem = card.locator("img").first
                    if img_elem and img_elem.count() > 0:
                        image_url = img_elem.get_attribute("src")
                    
                    if service_name and service_link:
                        services.append({
                            "name": service_name,
                            "url": service_link,
                            "price": price_text,
                            "image": image_url
                        })
                
                except Exception as e:
                    continue
            
            print(f"      ✓ Found {len(services)} services")
            return services
            
        except Exception as e:
            print(f"      ✗ Error: {e}")
            return []
        finally:
            page.close()

    def scrape_calculator(self, service_url: str) -> Dict[str, Any]:
        """Scrape calculator options for a service"""
        print(f"      📊 Scraping calculator from {service_url}")
        page = self.new_page()
        
        result = {
            "url": service_url,
            "option_groups": [],
            "error": None
        }
        
        try:
            page.goto(service_url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(2)
            
            # Wait for calculator
            try:
                page.wait_for_selector("div#productOptions", timeout=15000)
            except Exception as e:
                result["error"] = f"Calculator not found: {e}"
                return result
            
            calc_root = page.locator("div#productOptions")
            if calc_root.count() == 0:
                result["error"] = "productOptions not found"
                return result
            
            # Extract option groups (same logic as before)
            option_groups = calc_root.locator("div.form-group.option.option-container")
            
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
                                "label": option_label,
                                "visible_price": price_text,
                                "calculated_price_amount": float(data_price),
                                "calculated_price_prefix": data_price_prefix,
                                "default": is_checked
                            }
                            items.append(item)
                        
                        except:
                            continue
                    
                    result["option_groups"].append({
                        "title": group_title,
                        "type": opt_type,
                        "items": items
                    })
                
                except:
                    continue
            
            print(f"        ✓ {len(result['option_groups'])} calculator groups")
            return result
            
        except Exception as e:
            result["error"] = str(e)
            return result
        finally:
            page.close()

    def crawl(self, games_to_crawl: Optional[List[str]] = None):
        """Main crawl orchestration"""
        print("\n🚀 Starting hierarchical crawl...\n")
        
        # Step 1: Get games
        games_list = self.scrape_games_index()
        
        if games_to_crawl:
            games_list = [g for g in games_list if g["slug"] in games_to_crawl]
        
        # Step 2: For each game
        for game_idx, game in enumerate(games_list, 1):
            print(f"\n▶ [{game_idx}/{len(games_list)}] Game: {game['name']}")
            
            game_data = {
                "number": game_idx,
                "name": game["name"],
                "slug": game["slug"],
                "url": game["url"],
                "categories": []
            }
            
            # Step 3: Get categories
            categories = self.scrape_categories(game["url"])
            self._wait_delay()
            
            for cat_idx, category in enumerate(categories, 1):
                cat_number = f"{game_idx}.{cat_idx}"
                print(f"\n  ▶ [{cat_number}] Category: {category['name']}")
                
                category_data = {
                    "number": cat_number,
                    "name": category["name"],
                    "url": category["url"],
                    "services": []
                }
                
                # Step 4: Get services
                services = self.scrape_services(category["url"])
                self._wait_delay()
                
                for svc_idx, service in enumerate(services, 1):
                    svc_number = f"{game_idx}.{cat_idx}.{svc_idx}"
                    print(f"    ▶ [{svc_number}] Service: {service['name'][:50]}")
                    
                    service_data = {
                        "number": svc_number,
                        "name": service["name"],
                        "url": service["url"],
                        "price": service["price"],
                        "image": service["image"],
                        "calculator": None
                    }
                    
                    # Step 5: Get calculator
                    if service["url"]:
                        calc = self.scrape_calculator(service["url"])
                        service_data["calculator"] = calc
                        self._wait_delay()
                    
                    category_data["services"].append(service_data)
                
                game_data["categories"].append(category_data)
            
            self.data["games"].append(game_data)
        
        print(f"\n✅ Crawl complete!")
        return self.data

    def save_json(self, filepath: str):
        """Save raw data to JSON"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        print(f"✓ JSON saved: {filepath}")

    def export_excel(self, filepath: str):
        """Export to Excel with hierarchy"""
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        except ImportError:
            print("✗ openpyxl not installed. Install: pip install openpyxl")
            return
        
        print(f"📊 Exporting to Excel: {filepath}")
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Services"
        
        # Headers
        headers = [
            "Game #", "Game", "Category #", "Category", "Service #", "Service",
            "Price", "Calculator Group #", "Group Name", "Group Type",
            "Option #", "Option Name", "Option Price", "Option Type", "Is Default"
        ]
        ws.append(headers)
        
        # Styling
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border
        
        # Data rows
        for game in self.data.get("games", []):
            game_num = game["number"]
            game_name = game["name"]
            
            for category in game.get("categories", []):
                cat_num = category["number"]
                cat_name = category["name"]
                
                for service in category.get("services", []):
                    svc_num = service["number"]
                    svc_name = service["name"]
                    svc_price = service["price"] or ""
                    
                    calc = service.get("calculator", {})
                    groups = calc.get("option_groups", []) if calc else []
                    
                    if not groups:
                        row = [
                            game_num, game_name, cat_num, cat_name,
                            svc_num, svc_name, svc_price,
                            "", "", "", "", "", "", "", ""
                        ]
                        ws.append(row)
                    else:
                        for grp_idx, group in enumerate(groups, 1):
                            grp_num = f"{svc_num}.{grp_idx}"
                            grp_name = group.get("title", "")
                            grp_type = group.get("type", "")
                            
                            items = group.get("items", [])
                            if not items:
                                row = [
                                    game_num, game_name, cat_num, cat_name,
                                    svc_num, svc_name, svc_price,
                                    grp_num, grp_name, grp_type,
                                    "", "", "", "", ""
                                ]
                                ws.append(row)
                            else:
                                for opt_idx, option in enumerate(items, 1):
                                    opt_num = f"{grp_num}.{opt_idx}"
                                    opt_name = option.get("label", "")
                                    opt_price = option.get("visible_price", "")
                                    opt_type = option.get("type", "")
                                    opt_default = "Yes" if option.get("default") else "No"
                                    
                                    row = [
                                        game_num, game_name, cat_num, cat_name,
                                        svc_num, svc_name, svc_price,
                                        grp_num, grp_name, grp_type,
                                        opt_num, opt_name, opt_price, opt_type, opt_default
                                    ]
                                    ws.append(row)
        
        # Auto-adjust column widths
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
        
        # Freeze panes
        ws.freeze_panes = "A2"
        
        wb.save(filepath)
        print(f"✓ Excel saved: {filepath}")


def main():
    parser = argparse.ArgumentParser(
        description="Hierarchical Kingboost crawler: Games → Categories → Services → Calculator"
    )
    parser.add_argument("--games", nargs='+', help="Specific games to crawl (e.g., eft d2)")
    parser.add_argument("--output", default="kingboost_data", help="Output filename (no extension)")
    parser.add_argument("--headless", action="store_true", default=True)
    parser.add_argument("--delay", type=float, default=2.0, help="Delay between requests (seconds)")
    parser.add_argument("--json", action="store_true", help="Export JSON")
    parser.add_argument("--excel", action="store_true", help="Export Excel")
    parser.add_argument("--all", action="store_true", help="Export all formats (default)")
    
    args = parser.parse_args()
    
    crawler = KingboostCrawler(headless=args.headless, delay=args.delay)
    crawler.start()
    
    try:
        crawler.crawl(games_to_crawl=args.games)
        
        export_all = args.all or (not args.json and not args.excel)
        
        if args.json or export_all:
            crawler.save_json(f"{args.output}.json")
        if args.excel or export_all:
            crawler.export_excel(f"{args.output}.xlsx")
        
        print(f"\n✅ Done!")
    finally:
        crawler.stop()


if __name__ == "__main__":
    main()
