#!/usr/bin/env python3
"""Scrape a Kingboost game page with isolated calculator delta tests."""

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urljoin, urlparse

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from playwright.sync_api import Browser, Locator, Page, TimeoutError, sync_playwright


for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36"
)
CALCULATOR_SELECTOR = "#productOptions"
SERVICE_CARD_SELECTOR = "a.product_item[href], .product_item a[href]"
TOTAL_SELECTOR = (
    "#productOptions .product_sidebar_price .price-new, "
    "#productOptions .price-js-selector .price-new, "
    "#productOptions [data-total-price], "
    ".strange_block_product .price-new"
)
PRICE_RE = re.compile(r"([\u20ac$\u00a3])?\s*([0-9][0-9\s.,]*)")

CATEGORY_COLUMNS = ["order", "category_name", "category_url", "services_count"]
SERVICE_COLUMNS = ["order", "service_name", "base_price", "categories", "service_url"]
LOGIC_COLUMNS = [
    "service_name",
    "field_name",
    "field_type",
    "option_name",
    "is_default",
    "price_modifier",
]


def clean_text(value: Optional[str]) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def parse_price(text: str) -> Optional[Dict[str, Any]]:
    match = PRICE_RE.search(clean_text(text))
    if not match:
        return None
    raw = match.group(2).replace(" ", "")
    if "," in raw and "." in raw:
        raw = raw.replace(",", "") if raw.rfind(".") > raw.rfind(",") else raw.replace(".", "").replace(",", ".")
    elif "," in raw:
        raw = raw.replace(",", ".")
    try:
        return {"currency": match.group(1) or "", "amount": float(raw)}
    except ValueError:
        return None


def read_total(page: Page) -> str:
    values = page.locator(TOTAL_SELECTOR).all_inner_texts()
    for value in values:
        value = clean_text(value)
        if parse_price(value):
            return value
    raise RuntimeError("Total Price is present but does not contain a numeric price")


def wait_for_total_render(page: Page, timeout_ms: int = 20_000) -> str:
    deadline = time.monotonic() + (timeout_ms / 1000)
    last_error: Optional[Exception] = None
    while time.monotonic() < deadline:
        try:
            return read_total(page)
        except Exception as exc:
            last_error = exc
            page.wait_for_timeout(250)
    raise RuntimeError(f"Total Price did not render: {last_error}")


def wait_for_total_change(page: Page, old_text: str, timeout_ms: int) -> str:
    """Wait for a different rendered total; zero-price options safely time out."""
    try:
        page.wait_for_function(
            """
            ({selector, oldText}) => Array.from(document.querySelectorAll(selector))
              .some(el => el.offsetParent !== null &&
                el.textContent.replace(/\s+/g, ' ').trim() !== oldText)
            """,
            arg={"selector": TOTAL_SELECTOR, "oldText": clean_text(old_text)},
            timeout=timeout_ms,
        )
    except TimeoutError:
        pass
    return read_total(page)


def wait_for_total_value(page: Page, expected: str, timeout_ms: int) -> bool:
    try:
        page.wait_for_function(
            """
            ({selector, expected}) => Array.from(document.querySelectorAll(selector))
              .some(el => el.offsetParent !== null &&
                el.textContent.replace(/\s+/g, ' ').trim() === expected)
            """,
            arg={"selector": TOTAL_SELECTOR, "expected": clean_text(expected)},
            timeout=timeout_ms,
        )
        return True
    except TimeoutError:
        return False


def css_attr(name: str, value: str) -> str:
    return f"[{name}={json.dumps(value)}]"


def input_selector(item: Dict[str, Any]) -> str:
    if item.get("id"):
        return css_attr("id", item["id"])
    selector = item.get("tag", "input")
    if item.get("type"):
        selector += css_attr("type", item["type"])
    if item.get("name"):
        selector += css_attr("name", item["name"])
    if item.get("value") is not None:
        selector += css_attr("value", str(item["value"]))
    return selector


def option_label(container: Locator, fallback: str) -> str:
    for selector in (".product-name", ".product_title", ".product-title", "h3", "h2"):
        candidate = container.locator(selector).first
        if candidate.count():
            text = clean_text(candidate.inner_text())
            if text:
                return text
    return clean_text(fallback.splitlines()[0] if fallback else "")


def card_price(container: Locator) -> str:
    for selector in (".price-new", ".product-price", ".price"):
        candidate = container.locator(selector).first
        if candidate.count():
            text = clean_text(candidate.inner_text())
            if parse_price(text):
                return text
    match = PRICE_RE.search(clean_text(container.inner_text()))
    return clean_text(match.group(0)) if match else ""


def page_diagnostics(page: Page) -> str:
    try:
        body = clean_text(page.locator("body").inner_text(timeout=3_000))
    except Exception:
        body = ""
    cloudflare = "yes" if "security verification" in body.lower() or "cloudflare" in body.lower() else "no"
    return f"url={page.url}; title={clean_text(page.title())}; cloudflare={cloudflare}; body={body[:180]}"


def service_card_count(page: Page) -> int:
    return page.locator(SERVICE_CARD_SELECTOR).evaluate_all(
        """
        elements => {
          const urls = new Set();
          for (const el of elements) {
            const href = el.href || el.getAttribute('href') || '';
            if (href) urls.add(href);
          }
          return urls.size;
        }
        """
    )


def extract_service_cards(page: Page, base_url: str) -> List[Dict[str, str]]:
    cards = page.locator(SERVICE_CARD_SELECTOR).evaluate_all(
        """
        elements => {
          const clean = value => (value || '').replace(/\\s+/g, ' ').trim();
          const priceRe = /[€$£]\\s*[0-9][0-9\\s.,]*/;
          const byHref = new Map();
          for (const link of elements) {
            const href = link.href || link.getAttribute('href') || '';
            if (!href || byHref.has(href)) continue;
            const card = link.closest('.product_item, .product-layout, .product-card, article') || link;
            const titleNode = card.querySelector('.product-name, .product_title, .product-title, h3, h2') || link;
            const rawTitle = clean(titleNode.textContent);
            const cardText = clean(card.textContent);
            const priceNode = card.querySelector('.price-new, .product-price, .price');
            const priceText = clean(priceNode?.textContent || (cardText.match(priceRe) || [''])[0]);
            byHref.set(href, {
              href,
              service_name: rawTitle || clean(link.textContent).split(' Buy Now')[0] || 'Service',
              base_price: priceText
            });
          }
          return Array.from(byHref.values());
        }
        """
    )
    for card in cards:
        card["href"] = urljoin(base_url, card["href"])
        card["service_name"] = clean_text(card.get("service_name"))
        card["base_price"] = clean_text(card.get("base_price"))
    return cards


def page_number(url: str) -> int:
    try:
        value = parse_qs(urlparse(url).query).get("page", ["1"])[0]
        return int(value)
    except Exception:
        return 1


def next_pagination_url(page: Page, current_url: str, visited: set[str]) -> Optional[str]:
    current_page = page_number(current_url)
    candidates = page.locator('a[href*="page="]').evaluate_all(
        """
        elements => elements.map(a => a.href || a.getAttribute('href') || '').filter(Boolean)
        """
    )
    next_urls = []
    for href in candidates:
        absolute = urljoin(current_url, href)
        normalized = absolute.rstrip("/")
        if normalized in visited:
            continue
        number = page_number(absolute)
        if number > current_page:
            next_urls.append((number, absolute))
    if not next_urls:
        return None
    return sorted(next_urls, key=lambda item: item[0])[0][1]


def load_all_services(page: Page, scroll_wait_ms: int) -> int:
    previous = -1
    stable_rounds = 0
    for round_index in range(120):
        count = service_card_count(page)
        stable_rounds = stable_rounds + 1 if count == previous else 0
        if stable_rounds >= 5:
            return count
        previous = count
        page.evaluate(
            """
            ({roundIndex}) => {
              const max = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
              const step = Math.max(600, Math.floor(window.innerHeight * 0.85));
              const next = Math.min(max, roundIndex * step);
              window.scrollTo(0, next);
            }
            """,
            {"roundIndex": round_index + 1},
        )
        page.wait_for_timeout(scroll_wait_ms)
    return service_card_count(page)


def wait_for_service_cards(page: Page, timeout_ms: int) -> None:
    deadline = time.monotonic() + timeout_ms / 1000
    last_count = 0
    while time.monotonic() < deadline:
        try:
            last_count = service_card_count(page)
            if last_count:
                return
        except Exception:
            pass
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(500)
    raise TimeoutError(f"Service cards did not load; count={last_count}; {page_diagnostics(page)}")


def collect_category_services(
    page: Page,
    category: Dict[str, Any],
    services_by_url: Dict[str, Dict[str, Any]],
    scroll_wait_ms: int,
) -> None:
    category_urls = set()
    visited_pages: set[str] = set()
    while True:
        visited_pages.add(page.url.rstrip("/"))
        try:
            wait_for_service_cards(page, 45_000)
            total_cards = load_all_services(page, scroll_wait_ms)
            cards = extract_service_cards(page, category["category_url"])
        except Exception as exc:
            if category_urls:
                print(f"  WARN: pagination stopped after {len(category_urls)} services: {exc}", flush=True)
                break
            raise
        print(
            f"  page {page_number(page.url)} cards: {len(cards)} unique links after lazy-load count={total_cards}",
            flush=True,
        )
        if cards:
            preview = ", ".join(card["service_name"] for card in cards[:3])
            tail = cards[-1]["service_name"]
            print(f"  preview: {preview}; last: {tail}", flush=True)

        for card in cards:
            service_url = card["href"]
            category_urls.add(service_url)
            service = services_by_url.setdefault(
                service_url,
                {
                    "order": len(services_by_url) + 1,
                    "service_name": card["service_name"],
                    "base_price": card["base_price"],
                    "categories": [],
                    "service_url": service_url,
                },
            )
            if category["category_name"] not in service["categories"]:
                service["categories"].append(category["category_name"])

        next_url = next_pagination_url(page, page.url, visited_pages)
        if not next_url:
            break
        print(f"  pagination -> {next_url}", flush=True)
        try:
            page.goto(next_url, wait_until="domcontentloaded", timeout=60_000)
        except Exception as exc:
            print(f"  WARN: pagination navigation failed: {exc}", flush=True)
            break
    category["services_count"] = len(category_urls)


def discover_game(browser: Browser, page: Page, game_url: str, scroll_wait_ms: int) -> tuple[List[Dict], List[Dict]]:
    page.goto(game_url, wait_until="domcontentloaded", timeout=60_000)
    try:
        page.wait_for_selector(f".zmenu-button, {SERVICE_CARD_SELECTOR}", state="attached", timeout=45_000)
    except TimeoutError as exc:
        raise RuntimeError(f"Game page did not expose categories or service cards: {page_diagnostics(page)}") from exc

    categories: List[Dict[str, Any]] = []
    seen_categories = set()
    buttons = page.locator(".zmenu-button")
    for index in range(buttons.count()):
        button = buttons.nth(index)
        name = clean_text(button.inner_text())
        href = button.get_attribute("href") or button.get_attribute("data-href") or game_url
        category_url = urljoin(game_url, href)
        key = (name, category_url)
        if name and key not in seen_categories:
            seen_categories.add(key)
            categories.append({"order": len(categories) + 1, "category_name": name, "category_url": category_url})

    if not categories:
        title = clean_text(page.locator("h1").first.inner_text()) if page.locator("h1").count() else "Main"
        categories.append({"order": 1, "category_name": title or "Main", "category_url": game_url})

    services_by_url: Dict[str, Dict[str, Any]] = {}
    for index, category in enumerate(categories):
        print(f"Discovering category: {category['category_name']}", flush=True)
        if not index and category["category_url"].rstrip("/") == game_url.rstrip("/"):
            try:
                collect_category_services(page, category, services_by_url, scroll_wait_ms)
            except Exception as exc:
                category["services_count"] = 0
                print(f"  WARN: category skipped, service cards did not load: {exc}", flush=True)
            continue

        category_context = browser.new_context(user_agent=USER_AGENT)
        category_page = category_context.new_page()
        try:
            category_page.goto(category["category_url"], wait_until="domcontentloaded", timeout=60_000)
            try:
                collect_category_services(category_page, category, services_by_url, scroll_wait_ms)
            except Exception as exc:
                category["services_count"] = 0
                print(f"  WARN: category skipped, service cards did not load: {exc}", flush=True)
        finally:
            category_context.close()

    return categories, list(services_by_url.values())


def snapshot_controls(page: Page) -> List[Dict[str, Any]]:
    root = page.locator(CALCULATOR_SELECTOR)
    return root.locator(
        "input[type=radio], input[type=checkbox], select, input[type=range], "
        "input[type=number], input[name=quantity], input[data-min][data-max]"
    ).evaluate_all(
        """
        elements => {
          const clean = value => (value || '').replace(/\s+/g, ' ').trim();
          const moneyRe = /[€$£]\s*[0-9][0-9\s.,]*/;
          const cssVisible = node => {
            if (!node || !(node instanceof HTMLElement)) return false;
            if (node.closest('[hidden]')) return false;
            const style = getComputedStyle(node);
            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
            const rect = node.getBoundingClientRect();
            return rect.width > 0 && rect.height > 0;
          };
          const optionBox = el => {
            const label = el.id ? document.querySelector(`label[for="${CSS.escape(el.id)}"]`) : null;
            return el.closest('.option-value-container, .form-check, .radio, .checkbox') || label || el;
          };
          const controlBox = el => el.closest('.option-container, .form-group, .quantity, .product-quantity') || optionBox(el);
          const visible = el => {
            if (el.disabled || el.closest('[hidden], .option-value-container.hidden')) return false;
            if (el.type === 'radio' || el.type === 'checkbox') {
              return cssVisible(optionBox(el)) || cssVisible(controlBox(el));
            }
            if (el.tagName === 'SELECT') {
              return cssVisible(el) || cssVisible(controlBox(el));
            }
            return cssVisible(el) && cssVisible(controlBox(el));
          };
          const title = el => {
            const box = controlBox(el);
            const header = box?.querySelector('.control-label');
            const label = header?.querySelector('span[data-tooltip], span:not(.icon_question):not(.icon_question_info)') ||
              box?.querySelector('legend') || header;
            return clean(label?.textContent || el.getAttribute('aria-label') || el.name || el.id || 'Field')
              .replace(/:$/, '').trim();
          };
          const visiblePrice = source => {
            const text = clean(source?.textContent || source || '');
            const money = text.match(moneyRe);
            if (money) return clean(money[0]).replace(/^([€$£])\s+/, '$1');
            return /\bFREE\b/i.test(text) ? 'FREE' : '';
          };
          const label = el => {
            const target = el.id ? document.querySelector(`label[for="${CSS.escape(el.id)}"]`) : null;
            const own = target || el.closest('.option-value-container')?.querySelector('label');
            const text = clean(own?.childNodes[0]?.textContent || own?.textContent || el.value || 'Option');
            return clean(text.replace(moneyRe, '').replace(/\bFREE\b/ig, '').replace(/\(\s*\)/g, '')) || text;
          };
          const item = el => ({
            tag: el.tagName.toLowerCase(), id: el.id || '', name: el.name || '',
            type: (el.type || '').toLowerCase(), value: el.value,
            label: label(el), checked: Boolean(el.checked),
            visible_price: visiblePrice(optionBox(el)),
            modifier: el.dataset.priceNum || '', prefix: el.dataset.pricePrefix || ''
          });

          const result = [];
          const grouped = new Map();
          for (const el of elements.filter(visible)) {
            if (el.type === 'radio' || el.type === 'checkbox') {
              const key = `${el.type}:${el.name || el.id}`;
              if (!grouped.has(key)) grouped.set(key, {field_name: title(el), field_type: el.type, choices: []});
              grouped.get(key).choices.push(item(el));
            } else if (el.tagName === 'SELECT') {
              result.push({
                field_name: title(el), field_type: 'select', element: item(el),
                choices: Array.from(el.options).map(option => ({
                  value: option.value,
                  label: clean(option.textContent),
                  selected: option.selected,
                  visible_price: visiblePrice(option.textContent),
                  modifier: option.dataset.priceNum || '', prefix: option.dataset.pricePrefix || ''
                }))
              });
            } else {
              const kind = el.type === 'range' ? 'slider' : (el.name === 'quantity' ? 'quantity' : 'number');
              result.push({
                field_name: kind === 'quantity' ? 'QUANTITY' : title(el), field_type: kind, element: item(el),
                min: el.min || el.dataset.min || '', max: el.max || el.dataset.max || '',
                default: el.value, step: el.step && el.step !== 'any' ? el.step : '1'
              });
            }
          }
          return [...grouped.values(), ...result];
        }
        """
    )


def modifier_text(base_text: str, new_text: str, item: Dict[str, Any]) -> str:
    visible_price = clean_text(str(item.get("visible_price") or ""))
    if visible_price:
        return visible_price

    raw_modifier = str(item.get("modifier") or "")

    base = parse_price(base_text)
    new = parse_price(new_text)
    if base and new:
        delta = new["amount"] - base["amount"]
        symbol = new["currency"] or base["currency"]
        return f"{delta:+.2f} {symbol}".strip()
    if raw_modifier:
        return raw_modifier
    return "Unavailable"


def set_numeric(page: Page, element: Dict[str, Any], value: str) -> None:
    page.locator(input_selector(element)).evaluate(
        """(el, value) => {
          el.value = value;
          el.dispatchEvent(new Event('input', {bubbles: true}));
          el.dispatchEvent(new Event('change', {bubbles: true}));
        }""",
        value,
    )


def click_input(page: Page, item: Dict[str, Any]) -> None:
    page.locator(input_selector(item)).evaluate("el => el.click()")


def restore_and_verify(page: Page, action, base_total: str, service_url: str, timeout_ms: int) -> bool:
    action()
    if wait_for_total_value(page, base_total, timeout_ms):
        return True
    try:
        page.goto(service_url, wait_until="domcontentloaded", timeout=60_000)
        wait_for_total_render(page)
        return clean_text(read_total(page)) == clean_text(base_total)
    except Exception:
        return False


def service_time_exceeded(started_at: float, max_seconds: float) -> bool:
    return max_seconds > 0 and (time.monotonic() - started_at) > max_seconds


def scrape_calculator(page: Page, service: Dict[str, Any], timeout_ms: int, max_service_seconds: float) -> List[Dict[str, Any]]:
    started_at = time.monotonic()
    page.goto(service["service_url"], wait_until="domcontentloaded", timeout=60_000)
    page.wait_for_selector(CALCULATOR_SELECTOR, state="attached", timeout=20_000)
    base_total = wait_for_total_render(page)

    if page.locator("h1").count():
        service["service_name"] = clean_text(page.locator("h1").first.inner_text()) or service["service_name"]
    service["base_price"] = base_total
    controls = snapshot_controls(page)
    print(f"  calculator controls: {len(controls)}", flush=True)
    rows: List[Dict[str, Any]] = []

    def add_row(control: Dict[str, Any], name: str, is_default: bool, modifier: str) -> None:
        rows.append(
            {
                "service_name": service["service_name"],
                "field_name": control["field_name"],
                "field_type": control["field_type"],
                "option_name": clean_text(name),
                "is_default": is_default,
                "price_modifier": modifier,
            }
        )

    for control in controls:
        if service_time_exceeded(started_at, max_service_seconds):
            print(f"  WARN: service time limit reached after {len(rows)} calculator rows", flush=True)
            return rows
        kind = control["field_type"]
        if kind in {"radio", "checkbox"}:
            default_choice = next((choice for choice in control["choices"] if choice["checked"]), None)
            if kind == "radio" and not default_choice:
                add_row(control, "None selected", True, "Base")
            for choice in control["choices"]:
                if service_time_exceeded(started_at, max_service_seconds):
                    print(f"  WARN: service time limit reached after {len(rows)} calculator rows", flush=True)
                    return rows
                if choice["checked"]:
                    add_row(control, choice["label"], True, "Base")
                    continue
                before = read_total(page)
                click_input(page, choice)
                after = wait_for_total_change(page, before, timeout_ms)
                add_row(control, choice["label"], False, modifier_text(base_total, after, choice))

                if kind == "radio":
                    if not default_choice:
                        reset = lambda: page.goto(service["service_url"], wait_until="domcontentloaded", timeout=60_000)
                    else:
                        reset = lambda choice=default_choice: click_input(page, choice)
                else:
                    reset = lambda choice=choice: click_input(page, choice)
                if not restore_and_verify(page, reset, base_total, service["service_url"], timeout_ms):
                    print(f"  WARN: could not restore base after {control['field_name']} -> {choice['label']}")
                    return rows

        elif kind == "select":
            element = control["element"]
            selector = input_selector(element)
            default = next((choice for choice in control["choices"] if choice["selected"]), None)
            for choice in control["choices"]:
                if service_time_exceeded(started_at, max_service_seconds):
                    print(f"  WARN: service time limit reached after {len(rows)} calculator rows", flush=True)
                    return rows
                if choice["selected"]:
                    add_row(control, choice["label"], True, "Base")
                    continue
                before = read_total(page)
                page.locator(selector).select_option(value=choice["value"])
                after = wait_for_total_change(page, before, timeout_ms)
                add_row(control, choice["label"], False, modifier_text(base_total, after, choice))
                if not default:
                    raise RuntimeError(f"Select field has no default: {control['field_name']}")
                reset = lambda selector=selector, value=default["value"]: page.locator(selector).select_option(value=value)
                if not restore_and_verify(page, reset, base_total, service["service_url"], timeout_ms):
                    print(f"  WARN: could not restore base after {control['field_name']} -> {choice['label']}")
                    return rows

        else:
            default = float(control["default"] or 0)
            step = float(control["step"] or 1)
            minimum = control["min"] or ""
            maximum = control["max"] or ""
            details = f"default={default:g}; min={minimum or 'n/a'}; max={maximum or 'n/a'}"
            add_row(control, details, True, "Base")

            next_value = default + step
            if maximum and next_value > float(maximum):
                continue
            before = read_total(page)
            set_numeric(page, control["element"], f"{next_value:g}")
            after = wait_for_total_change(page, before, timeout_ms)
            add_row(control, f"{next_value:g} (+1 step)", False, modifier_text(base_total, after, control["element"]))
            reset = lambda element=control["element"], value=f"{default:g}": set_numeric(page, element, value)
            if not restore_and_verify(page, reset, base_total, service["service_url"], timeout_ms):
                print(f"  WARN: could not restore base after {control['field_name']} -> {next_value:g}")
                return rows

    return rows


def export_excel(path: Path, categories: List[Dict], services: List[Dict], logic: List[Dict]) -> None:
    category_frame = pd.DataFrame(categories, columns=CATEGORY_COLUMNS)
    service_rows = [dict(service, categories=", ".join(service["categories"])) for service in services]
    service_frame = pd.DataFrame(service_rows, columns=SERVICE_COLUMNS)
    logic_frame = pd.DataFrame(logic, columns=LOGIC_COLUMNS)

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        category_frame.to_excel(writer, sheet_name="Categories", index=False)
        service_frame.to_excel(writer, sheet_name="Services", index=False)
        logic_frame.to_excel(writer, sheet_name="Calculator_Logic", index=False)

        header_fill = PatternFill("solid", fgColor="1F4E78")
        for worksheet in writer.book.worksheets:
            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions
            worksheet.sheet_view.showGridLines = False
            for cell in worksheet[1]:
                cell.fill = header_fill
                cell.font = Font(color="FFFFFF", bold=True)
                cell.alignment = Alignment(vertical="center")
            for column in worksheet.columns:
                width = max(len(str(cell.value or "")) for cell in column) + 2
                worksheet.column_dimensions[column[0].column_letter].width = min(max(width, 12), 55)


def launch_browser(playwright, headless: bool) -> Browser:
    try:
        return playwright.chromium.launch(headless=headless)
    except Exception:
        return playwright.chromium.launch(channel="chrome", headless=headless)


def main() -> None:
    parser = argparse.ArgumentParser(description="Kingboost isolated-delta game scraper")
    parser.add_argument("--game-url", required=True)
    parser.add_argument("--output", default="kingboost_isolated.xlsx")
    parser.add_argument("--delay", type=float, default=2.0, help="Delay between service pages")
    parser.add_argument("--scroll-wait", type=int, default=900, help="Lazy-load wait in milliseconds")
    parser.add_argument("--timeout", type=int, default=1800, help="Price-change wait in milliseconds")
    parser.add_argument("--retries", type=int, default=2, help="Retries per service page")
    parser.add_argument("--max-service-seconds", type=float, default=240.0)
    parser.add_argument("--service-limit", type=int)
    parser.add_argument("--discover-only", action="store_true")
    parser.add_argument("--no-headless", action="store_true")
    args = parser.parse_args()

    output = Path(args.output)
    if output.suffix.lower() != ".xlsx":
        output = output.with_suffix(".xlsx")

    calculator_rows: List[Dict[str, Any]] = []
    with sync_playwright() as playwright:
        browser = launch_browser(playwright, headless=not args.no_headless)
        context = browser.new_context(user_agent=USER_AGENT)
        page = context.new_page()
        try:
            categories, services = discover_game(browser, page, args.game_url, args.scroll_wait)
            selected_services = services[: args.service_limit] if args.service_limit else services
            if not args.discover_only:
                for index, service in enumerate(selected_services, 1):
                    print(f"[{index}/{len(selected_services)}] {service['service_name']}")
                    last_error: Optional[Exception] = None
                    for attempt in range(args.retries + 1):
                        service_context = browser.new_context(user_agent=USER_AGENT)
                        service_page = service_context.new_page()
                        try:
                            calculator_rows.extend(
                                scrape_calculator(service_page, service, args.timeout, args.max_service_seconds)
                            )
                            last_error = None
                            break
                        except Exception as exc:
                            last_error = exc
                            if attempt < args.retries:
                                time.sleep(max(2.0, args.delay + random.uniform(1.0, 3.0)))
                        finally:
                            service_context.close()
                    if last_error:
                        print(f"  ERROR: {last_error}")
                    if index < len(selected_services):
                        time.sleep(max(0, args.delay + random.uniform(-0.4, 0.4)))
            export_excel(output, categories, services, calculator_rows)
        finally:
            context.close()
            browser.close()

    print(f"Saved: {output.resolve()}")


if __name__ == "__main__":
    main()
