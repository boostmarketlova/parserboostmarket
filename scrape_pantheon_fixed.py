#!/usr/bin/env python3
"""
Kingboost Pantheon Carry Parser - Fixed version
Parses the exact DOM structure with correct selectors
"""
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True, help="Service page URL")
    parser.add_argument("--output", default="pantheon_fixed.json", help="Output JSON file")
    parser.add_argument("--headless", action="store_true", help="Run headless")
    parser.add_argument("--no-headless", dest="headless", action="store_false", help="Run with browser visible")
    parser.set_defaults(headless=True)
    parser.add_argument("--timeout", type=int, default=5000, help="Wait timeout ms for changes")
    args = parser.parse_args()

    results = {
        "service_url": args.url,
        "collected_at": datetime.utcnow().isoformat() + "Z",
        "option_groups": [],
        "interactions": [],
        "xhr_responses": []
    }
    xhr_logs = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless)
        context = browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36'
        )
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
            if rtype in ("xhr", "fetch"):
                capture = True
            ctype = headers.get('content-type', '')
            if 'application/json' in ctype.lower():
                capture = True
            if capture:
                entry = {
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                    "url": response.url,
                    "status": response.status,
                    "request_method": response.request.method
                }
                try:
                    txt = response.text()
                    try:
                        entry["body_json"] = json.loads(txt)
                    except:
                        entry["body_text"] = txt[:500]  # truncate long responses
                except Exception as e:
                    entry["error"] = str(e)
                xhr_logs.append(entry)
                results['xhr_responses'].append(entry)

        page.on('response', on_response)

        print("Navigating to:", args.url)
        page.goto(args.url, wait_until="domcontentloaded", timeout=60000)
        
        # Wait for Cloudflare challenge to pass (if any)
        print("Waiting for page to fully load...")
        time.sleep(2)
        
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except:
            pass

        # Explicitly wait for productOptions to be available (JS might render it)
        print("Waiting for calculator to load...")
        try:
            page.wait_for_selector("div#productOptions", timeout=15000)
            print("Calculator loaded!")
        except Exception as e:
            print(f"Timeout waiting for calculator: {e}")
            # Save HTML for debugging
            try:
                html = page.content()
                Path(args.output.replace('.json', '_debug.html')).write_text(html, encoding='utf-8')
                print(f"Saved debug HTML to {args.output.replace('.json', '_debug.html')}")
            except:
                pass
            browser.close()
            Path(args.output).write_text(
                json.dumps(results, ensure_ascii=False, indent=2),
                encoding='utf-8'
            )
            return

        # Find calculator root
        calc_root = page.locator("div#productOptions")
        if calc_root.count() == 0:
            print("ERROR: productOptions still not found after wait")
            browser.close()
            Path(args.output).write_text(
                json.dumps(results, ensure_ascii=False, indent=2),
                encoding='utf-8'
            )
            return

        print("Found calculator container")

        # Find all option groups: div.form-group.option.option-container
        option_groups = calc_root.locator("div.form-group.option.option-container")
        print(f"Found {option_groups.count()} option groups")

        # Extract option group metadata
        for gi in range(option_groups.count()):
            og = option_groups.nth(gi)
            try:
                # Get group title from control-label
                control_label = og.locator("div.control-label")
                group_title = ""
                if control_label.count() > 0:
                    # Try data-tooltip first
                    tooltip_span = control_label.nth(0).locator("span[data-tooltip]")
                    if tooltip_span.count() > 0:
                        raw_title = tooltip_span.nth(0).inner_text().strip()
                        # Clean up trailing colon and spaces
                        group_title = raw_title.rstrip(":")
                    else:
                        # Fallback: first span
                        first_span = control_label.nth(0).locator("span").nth(0)
                        if first_span.count() > 0:
                            raw_title = first_span.inner_text().strip()
                            group_title = raw_title.rstrip(":")

                # Get option type
                opt_type = og.get_attribute("data-option-type") or "unknown"
                
                print(f"  Group {gi}: '{group_title}' (type: {opt_type})")

                # Extract options in this group
                items = []
                value_containers = og.locator("div.option-value-container")
                print(f"    Found {value_containers.count()} options")

                for oi in range(value_containers.count()):
                    val_cont = value_containers.nth(oi)
                    try:
                        # Get input element
                        inp = val_cont.locator("input[type='radio'], input[type='checkbox']")
                        if inp.count() == 0:
                            continue
                        inp = inp.nth(0)

                        inp_id = inp.get_attribute("id") or ""
                        inp_value = inp.get_attribute("value") or ""
                        inp_type = inp.get_attribute("type") or "unknown"
                        is_checked = inp.get_attribute("checked") is not None

                        # Get label text and price
                        label_elem = val_cont.locator(f"label[for='{inp_id}']")
                        if label_elem.count() == 0:
                            label_elem = val_cont.locator("label")

                        option_label = ""
                        price_text = None

                        if label_elem.count() > 0:
                            lab = label_elem.nth(0)
                            # Get full text from label
                            full_text = lab.inner_text().strip()
                            option_label = full_text

                            # Extract price from span.pric-option
                            price_span = lab.locator("span.pric-option")
                            if price_span.count() > 0:
                                price_text = price_span.nth(0).inner_text().strip()
                                # Remove price from label text if present
                                option_label = option_label.replace(price_text, "").replace("\n", " ").strip()

                        # Get data attributes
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
                        print(f"      {option_label} | {price_text or 'no price'}")

                    except Exception as e:
                        print(f"      Error parsing option: {e}")
                        continue

                # Add group to results
                results["option_groups"].append({
                    "id": f"group_{gi}",
                    "title": group_title,
                    "type": opt_type,
                    "items": items
                })

            except Exception as e:
                print(f"  Error parsing group {gi}: {e}")
                continue

        # Interaction phase: click each option and record price changes
        print("\n=== Interaction Phase ===")
        total_element = calc_root.locator("xpath=//*[contains(text(),'Total')]")
        if total_element.count() == 0:
            print("Warning: Total element not found")
            total_element = None
        else:
            total_element = total_element.nth(0)
            print(f"Total element: {total_element.inner_text() if total_element else 'Not found'}")

        for group_data in results["option_groups"]:
            group_title = group_data["title"]
            print(f"\nProcessing group: {group_title}")

            for item in group_data["items"]:
                option_label = item["label"]
                before_total = None

                if total_element:
                    try:
                        before_total = total_element.inner_text().strip()
                    except:
                        pass

                # Try to click the option
                action_result = None
                try:
                    inp_selector = f"#{item['id']}"
                    inp_elem = page.locator(inp_selector)
                    if inp_elem.count() > 0:
                        inp_elem = inp_elem.nth(0)
                        inp_elem.click()
                        action_result = "clicked"
                        print(f"  Clicked: {option_label}")
                except Exception as e:
                    print(f"  Error clicking {option_label}: {e}")
                    action_result = f"error: {e}"

                # Wait for total to change or record current
                after_total = None
                if total_element and action_result == "clicked":
                    time.sleep(0.5)  # brief wait for DOM update
                    try:
                        after_total = total_element.inner_text().strip()
                    except:
                        pass

                interaction = {
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                    "group": group_title,
                    "option_label": option_label,
                    "action": action_result,
                    "before_total": before_total,
                    "after_total": after_total,
                    "parsed_before": parse_price(before_total or ""),
                    "parsed_after": parse_price(after_total or "")
                }
                results["interactions"].append(interaction)

        browser.close()

    # Save results
    outpath = Path(args.output)
    outpath.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"\nSaved to {outpath}")


if __name__ == "__main__":
    main()
