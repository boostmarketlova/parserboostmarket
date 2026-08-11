#!/usr/bin/env python3
import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path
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


def find_calculator_root(page):
    candidates = page.locator("text=/Customize Your Order/i")
    if candidates.count() > 0:
        return candidates.nth(0).locator("..")
    total_candidates = page.locator("text=/Total/i")
    if total_candidates.count() > 0:
        return total_candidates.nth(0).locator("xpath=ancestor::div[1]")
    return page.locator("body")


def find_total_element(root):
    total_label = root.locator("text=/Total/i")
    if total_label.count() > 0:
        candidate = total_label.locator("xpath=following::text()[normalize-space()][1]")
        if candidate.count() > 0:
            return candidate.nth(0)
        anc = total_label.nth(0).locator("xpath=ancestor::div[1]//*[contains(text(),'€') or contains(text(),'$') or contains(text(),'£')]")
        if anc.count() > 0:
            return anc.nth(0)
    cur = root.locator("xpath=.//*[contains(text(),'€') or contains(text(),'$') or contains(text(),'£')]")
    return cur.nth(0) if cur.count() > 0 else None


def collect_groups(root):
    groups = []
    # Find option containers: div.form-group.option.option-container
    containers = root.locator("div.form-group.option.option-container")
    print(f"Found {containers.count()} option groups (by .form-group.option.option-container)")
    
    for i in range(containers.count()):
        cont = containers.nth(i)
        try:
            # Extract title from div.control-label span[data-tooltip] or first span
            label_div = cont.locator("div.control-label")
            if label_div.count() > 0:
                title_span = label_div.nth(0).locator("span[data-tooltip]")
                if title_span.count() > 0:
                    title = title_span.nth(0).inner_text().strip()
                else:
                    # fallback to first span
                    first_span = label_div.nth(0).locator("span").nth(0)
                    title = first_span.inner_text().strip() if first_span.count() > 0 else f"group_{i}"
            else:
                title = f"group_{i}"
        except Exception as e:
            print(f"Error extracting title for group {i}: {e}")
            title = f"group_{i}"
        
        # Get option type from data-option-type attribute
        try:
            opt_type = cont.get_attribute("data-option-type") or "unknown"
        except:
            opt_type = "unknown"
        
        groups.append({
            "title": title,
            "opt_type": opt_type,
            "container": cont,
            "index": i
        })
    
    return groups


def extract_options(container):
    items = []
    inputs = container.locator("input[type='radio'], input[type='checkbox']")
    for j in range(inputs.count()):
        inp = inputs.nth(j)
        try:
            id_attr = inp.get_attribute("id") or inp.get_attribute("name") or f"input_{j}"
            label = ""
            if id_attr:
                lab = container.locator(f"label[for='{id_attr}']")
                if lab.count() > 0:
                    label = lab.first().inner_text().strip()
            if not label:
                parent_label = inp.locator("xpath=ancestor::label[1]")
                if parent_label.count() > 0:
                    label = parent_label.first().inner_text().strip()
            price_text = None
            sibling = inp.locator("xpath=following::text()[contains(.,'€') or contains(.,'$') or contains(.,'£')][1]")
            if sibling.count() > 0:
                price_text = sibling.first().inner_text().strip()
            else:
                sp = inp.locator("xpath=ancestor::label[1]//*[contains(text(),'€') or contains(text(),'$') or contains(text(),'£')][1]")
                if sp.count() > 0:
                    price_text = sp.first().inner_text().strip()
            items.append({
                "id": id_attr,
                "type": inp.get_attribute("type"),
                "label": label,
                "visible_price_text": price_text,
                "default": inp.is_checked()
            })
        except Exception:
            continue
    selects = container.locator("select")
    for j in range(selects.count()):
        sel = selects.nth(j)
        try:
            name = sel.get_attribute("name") or sel.get_attribute("id") or f"select_{j}"
            options = []
            opts = sel.locator("option")
            for k in range(opts.count()):
                o = opts.nth(k)
                txt = o.inner_text().strip()
                price_text = None
                p = re.search(r'([€$£]\s*[0-9,.]+)', txt)
                if p:
                    price_text = p.group(1)
                options.append({"value": o.get_attribute("value"), "label": txt, "visible_price_text": price_text, "default": o.get_attribute("selected") is not None})
            items.append({
                "id": name,
                "type": "select",
                "label": sel.get_attribute("aria-label") or name,
                "options": options
            })
        except Exception:
            continue
    return items


def wait_for_total_change(page, total_el, prev_text, timeout=3000):
    start = time.time()
    timeout_s = timeout/1000.0
    while time.time() - start < timeout_s:
        try:
            cur = total_el.inner_text().strip()
        except:
            cur = None
        if cur != prev_text:
            return cur
        time.sleep(0.12)
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True, help="Service page URL")
    parser.add_argument("--output", default="out_with_xhr.json", help="Output JSON file")
    parser.add_argument("--headless", action="store_true", help="Run headless")
    parser.add_argument("--no-headless", dest="headless", action="store_false", help="Run with browser visible")
    parser.set_defaults(headless=True)
    parser.add_argument("--timeout", type=int, default=5000, help="Wait timeout ms for changes")
    parser.add_argument("--save-html", action="store_true", help="Save page HTML for debugging")
    parser.add_argument("--save-screenshot", action="store_true", help="Save screenshot")
    args = parser.parse_args()

    results = {"service_url": args.url, "collected_at": datetime.utcnow().isoformat() + "Z", "option_groups": [], "interactions": [], "xhr_responses": []}
    xhr_logs = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless)
        context = browser.new_context()
        page = context.new_page()

        def on_response(response):
            try:
                rtype = response.request.resource_type
            except:
                rtype = None
            try:
                headers = response.headers
            except:
                headers = {}
            capture = False
            if rtype in ("xhr","fetch"):
                capture = True
            ctype = headers.get('content-type','')
            if 'application/json' in ctype.lower():
                capture = True
            if capture:
                entry = {"timestamp": datetime.utcnow().isoformat() + "Z", "url": response.url, "status": response.status, "request_method": response.request.method}
                try:
                    post = response.request.post_data
                    if post:
                        entry["request_post_data"] = post
                except:
                    pass
                try:
                    txt = response.text()
                    try:
                        entry["body_json"] = json.loads(txt)
                    except:
                        entry["body_text"] = txt
                except Exception as e:
                    entry["error"] = str(e)
                xhr_logs.append(entry)
                results.setdefault('xhr_responses', []).append(entry)

        page.on('response', on_response)

        print("Navigating to:", args.url)
        page.goto(args.url, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except:
            pass

        # Save HTML for debugging
        if args.save_html:
            html_content = page.content()
            html_path = Path(args.output).stem + "_page.html"
            Path(html_path).write_text(html_content, encoding='utf-8')
            print(f"Saved HTML to {html_path}")

        # Save screenshot
        if args.save_screenshot:
            screenshot_path = Path(args.output).stem + "_screenshot.png"
            page.screenshot(path=str(screenshot_path))
            print(f"Saved screenshot to {screenshot_path}")

        root = find_calculator_root(page)
        total_el = find_total_element(root)
        try:
            total_text = total_el.inner_text().strip() if total_el else None
        except:
            total_text = None
        results["initial_total_text"] = total_text

        groups = collect_groups(root)
        print(f"Detected {len(groups)} candidate groups (by headings).")

        for gidx, g in enumerate(groups):
            title = g["title"]
            if not title:
                continue
            try:
                h = page.locator(f"text=/{re.escape(title)}/i").first()
                container = h.locator("xpath=following-sibling::*[descendant::input or descendant::select or descendant::button][1]")
                if container.count() == 0:
                    container = h.locator("xpath=ancestor::div[1]")
            except:
                container = root
            items = extract_options(container)
            norm_items = []
            for it in items:
                nit = it.copy()
                nit["visible_price"] = parse_price(it.get("visible_price_text") or "")
                norm_items.append(nit)
            results["option_groups"].append({"id": f"group_{gidx}", "title": title, "items": norm_items})

        for g in results["option_groups"]:
            title = g["title"]
            print("Processing group:", title)
            try:
                h = page.locator(f"text=/{re.escape(title)}/i").first()
                container = h.locator("xpath=following-sibling::*[descendant::input or descendant::select or descendant::button][1]")
                if container.count() == 0:
                    container = h.locator("xpath=ancestor::div[1]")
            except:
                container = root
            for item in g["items"]:
                before = total_text
                action = None
                pre_xhr_count = len(xhr_logs)
                try:
                    if item["type"] in ("radio","checkbox"):
                        inp = None
                        if item.get("id"):
                            sel = f"#{item['id']}"
                            if page.locator(sel).count() > 0:
                                inp = page.locator(sel).first()
                        if inp:
                            inp.click()
                            action = "click_input"
                        else:
                            lab = container.locator(f"label:has-text('{item.get('label','')}')").first()
                            if lab and lab.count() > 0:
                                lab.click()
                                action = "click_label"
                            else:
                                candidate = container.locator(f"input[type='{item.get('type')}'] >> xpath=..:has-text('{item.get('label','')}')").first()
                                if candidate.count() > 0:
                                    candidate.click()
                                    action = "click_input_parent"
                    elif item["type"] == "select":
                        sel_name = item["id"]
                        if sel_name and page.locator(f"select[name='{sel_name}']").count() > 0:
                            sel = page.locator(f"select[name='{sel_name}']").first()
                            opts = sel.locator("option")
                            if opts.count() > 0:
                                chosen = None
                                for k in range(opts.count()):
                                    o = opts.nth(k)
                                    if not o.get_attribute("selected"):
                                        chosen = o.get_attribute("value")
                                        break
                                if chosen is None:
                                    chosen = opts.nth(0).get_attribute("value")
                                sel.select_option(chosen)
                                action = f"select_option:{chosen}"
                    else:
                        lab = container.locator(f"text=/{re.escape(item.get('label',''))}/i").first()
                        if lab and lab.count() > 0:
                            lab.click()
                            action = "click_text"
                except Exception as e:
                    print("Action error:", e)
                new_text = None
                if total_el:
                    new_text = wait_for_total_change(page, total_el, before, timeout=args.timeout)
                post_xhrs = xhr_logs[pre_xhr_count:]
                if post_xhrs:
                    triggered_xhrs = post_xhrs
                else:
                    triggered_xhrs = []
                if new_text is None and total_el:
                    try:
                        new_text = total_el.inner_text().strip()
                    except:
                        new_text = None
                total_text = new_text or total_text
                interaction = {
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                    "group": title,
                    "option_label": item.get("label"),
                    "action": action,
                    "before_total_text": before,
                    "after_total_text": new_text,
                    "parsed_before": parse_price(before or ""),
                    "parsed_after": parse_price(new_text or ""),
                    "triggered_xhr_count": len(triggered_xhrs),
                    "triggered_xhr": triggered_xhrs
                }
                results["interactions"].append(interaction)

        browser.close()

    outpath = Path(args.output)
    outpath.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print("Saved to", outpath)


if __name__ == "__main__":
    main()
