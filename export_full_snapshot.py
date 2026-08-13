import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill


BASE = Path("battlefield_6_full")
META_PATH = BASE.with_name(BASE.name + "_metadata.json")
STATES_PATH = BASE.with_name(BASE.name + "_states.jsonl")
ERRORS_PATH = BASE.with_name(BASE.name + "_errors.jsonl")
OUT_PATH = BASE.with_name(BASE.name + "_snapshot.xlsx")
MAX_EXCEL_TEXT = 8000


def add_header(ws, headers):
    fill = PatternFill("solid", fgColor="1F2937")
    row = []
    for title in headers:
        cell = WriteOnlyCell(ws, value=title)
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = fill
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        row.append(cell)
    ws.append(row)


def selected_options(options):
    return excel_text("; ".join(
        f"{item.get('group', '')}: {item.get('label') or item.get('value', '')}"
        for item in options or []
    ))


def excel_text(value):
    if value is None:
        return None
    text = str(value)
    text = "".join(ch for ch in text if ch in "\t\n\r" or ord(ch) >= 32)
    if len(text) > MAX_EXCEL_TEXT:
        return text[:MAX_EXCEL_TEXT] + " ... [truncated for Excel]"
    return text


def load_json(path):
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def main():
    meta = load_json(META_PATH)
    wb = Workbook(write_only=True)

    categories_ws = wb.create_sheet("Categories")
    add_header(categories_ws, ["order", "category_name", "category_url", "services_count"])
    for category in meta.get("categories", []):
        categories_ws.append([
            category.get("order"),
            excel_text(category.get("name")),
            excel_text(category.get("url")),
            len(category.get("service_urls", [])),
        ])

    services_ws = wb.create_sheet("Services")
    add_header(services_ws, [
        "order",
        "service_name",
        "base_price",
        "categories",
        "service_url",
        "calculator_completed",
        "states_count",
    ])
    for service in meta.get("services", []):
        calculator = service.get("calculator") or {}
        services_ws.append([
            service.get("order"),
            excel_text(service.get("name")),
            excel_text(service.get("base_price")),
            excel_text(", ".join(service.get("categories", []))),
            excel_text(service.get("url")),
            calculator.get("completed"),
            calculator.get("states_count"),
        ])

    options_ws = wb.create_sheet("Calculator Options")
    add_header(options_ws, [
        "service_order",
        "service_name",
        "option_title",
        "option_kind",
        "choices_count",
        "choices",
    ])
    for service in meta.get("services", []):
        calculator = service.get("calculator") or {}
        for option in calculator.get("option_catalog", []):
            choices = option.get("choices", [])
            options_ws.append([
                service.get("order"),
                excel_text(service.get("name")),
                excel_text(option.get("title")),
                excel_text(option.get("kind")),
                len(choices),
                excel_text("; ".join(str(choice.get("label") or choice.get("value", "")) for choice in choices)),
            ])

    sheet_index = 1
    states_ws = wb.create_sheet("Price States")
    add_header(states_ws, [
        "state_number",
        "service_state_number",
        "service_order",
        "service_name",
        "categories",
        "total_text",
        "currency",
        "amount",
        "selected_options",
        "service_url",
        "collected_at",
    ])
    rows_in_sheet = 1
    max_rows = 1_048_000
    if STATES_PATH.exists():
        with STATES_PATH.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    state = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rows_in_sheet >= max_rows:
                    sheet_index += 1
                    states_ws = wb.create_sheet(f"Price States {sheet_index}")
                    add_header(states_ws, [
                        "state_number",
                        "service_state_number",
                        "service_order",
                        "service_name",
                        "categories",
                        "total_text",
                        "currency",
                        "amount",
                        "selected_options",
                        "service_url",
                        "collected_at",
                    ])
                    rows_in_sheet = 1
                total = state.get("total") or {}
                states_ws.append([
                    state.get("state_number"),
                    state.get("service_state_number"),
                    state.get("service_order"),
                    excel_text(state.get("service_name")),
                    excel_text(", ".join(state.get("categories", []))),
                    excel_text(total.get("text")),
                    excel_text(total.get("currency")),
                    total.get("amount"),
                    selected_options(state.get("options")),
                    excel_text(state.get("service_url")),
                    excel_text(state.get("collected_at")),
                ])
                rows_in_sheet += 1

    errors_ws = wb.create_sheet("Errors")
    add_header(errors_ws, ["service_url", "error"])
    if ERRORS_PATH.exists():
        with ERRORS_PATH.open("r", encoding="utf-8") as fh:
            for line in fh:
                try:
                    error = json.loads(line)
                except json.JSONDecodeError:
                    continue
                errors_ws.append([excel_text(error.get("service_url")), excel_text(error.get("error"))])

    for ws in wb.worksheets:
        widths = {
            "A": 14,
            "B": 22,
            "C": 18,
            "D": 28,
            "E": 42,
            "F": 18,
            "G": 14,
            "H": 12,
            "I": 90,
            "J": 48,
            "K": 24,
        }
        for column, width in widths.items():
            ws.column_dimensions[column].width = width

    wb.save(OUT_PATH)
    print(OUT_PATH.resolve())


if __name__ == "__main__":
    main()
