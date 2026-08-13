#!/usr/bin/env python3
"""Run the Kingboost game scraper for many game URLs sequentially."""

import argparse
import csv
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse


TRANSIENT_ERROR_PATTERNS = {
    "dns_error": [
        "ERR_NAME_NOT_RESOLVED",
        "ERR_INTERNET_DISCONNECTED",
        "ERR_NETWORK_CHANGED",
        "ERR_CONNECTION_RESET",
        "ERR_CONNECTION_TIMED_OUT",
        "ERR_TIMED_OUT",
    ],
    "timeout": [
        "TimeoutError",
        "Timeout ",
        "timed out",
    ],
    "cloudflare": [
        "cloudflare=yes",
        "Just a moment",
        "security verification",
        "challenge-platform",
    ],
}

NOT_FOUND_ERROR_PATTERNS = [
    "title=Sorry, page not found",
    "Sorry, page not found",
]

PERMANENT_ERROR_PATTERNS = {
    "not_found": [
        "title=Sorry, page not found",
        "Sorry, page not found",
    ],
    "layout_not_found": [
        "Game page did not expose categories or service cards",
    ],
}

STATUS_COLUMNS = [
    "order",
    "url",
    "status",
    "attempt",
    "error_type",
    "started_at",
    "finished_at",
    "duration_seconds",
    "output_file",
    "log_file",
    "error_file",
]


def read_urls(path: Path) -> list[str]:
    urls: list[str] = []
    seen = set()
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = normalize_url_line(raw_line)
        if not line or line.startswith("#"):
            continue
        if line not in seen:
            urls.append(line)
            seen.add(line)
    return urls


def normalize_url_line(raw_line: str) -> str:
    line = raw_line.strip()
    if not line:
        return ""
    markdown = re.search(r"\((https?://[^)\s]+)\)", line)
    if markdown:
        return markdown.group(1).strip()
    url = re.search(r"https?://\S+", line)
    if url:
        return url.group(0).strip().strip(")")
    return line


def slug_from_url(url: str) -> str:
    parsed = urlparse(url)
    slug = parsed.path.strip("/").split("/")[-1] or parsed.netloc or "game"
    slug = re.sub(r"[^A-Za-z0-9]+", "_", slug).strip("_").lower()
    return slug or "game"


def unique_path(directory: Path, slug: str, suffix: str) -> Path:
    candidate = directory / f"{slug}{suffix}"
    if not candidate.exists():
        return candidate
    index = 2
    while True:
        candidate = directory / f"{slug}_{index}{suffix}"
        if not candidate.exists():
            return candidate
        index += 1


def ensure_status_header(path: Path) -> None:
    if not path.exists():
        return
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames == STATUS_COLUMNS:
            return
        rows = list(reader)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=STATUS_COLUMNS)
        writer.writeheader()
        for old_row in rows:
            writer.writerow({column: old_row.get(column, "") for column in STATUS_COLUMNS})


def append_status(path: Path, row: dict[str, object]) -> None:
    ensure_status_header(path)
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=STATUS_COLUMNS)
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def read_status(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def read_text_if_exists(path: Path, max_chars: int = 20_000) -> str:
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    if len(text) <= max_chars:
        return text
    return text[-max_chars:]


def classify_error(stderr_text: str, stdout_text: str = "") -> str:
    combined = f"{stderr_text}\n{stdout_text}".lower()
    if any(pattern.lower() in combined for pattern in NOT_FOUND_ERROR_PATTERNS):
        return "not_found"
    for pattern in TRANSIENT_ERROR_PATTERNS["cloudflare"]:
        if pattern.lower() in combined:
            return "cloudflare"
    for error_type, patterns in PERMANENT_ERROR_PATTERNS.items():
        if any(pattern.lower() in combined for pattern in patterns):
            return error_type
    for error_type, patterns in TRANSIENT_ERROR_PATTERNS.items():
        if any(pattern.lower() in combined for pattern in patterns):
            return error_type
    return "unknown"


def is_retryable(error_type: str) -> bool:
    return error_type in TRANSIENT_ERROR_PATTERNS or error_type == "unknown"


def write_url_list(path: Path, urls: list[str]) -> None:
    path.write_text("\n".join(urls) + ("\n" if urls else ""), encoding="utf-8")


def build_failed_urls_from_status(status_path: Path, output_path: Path) -> list[str]:
    failed_urls: list[str] = []
    seen_saved = {row["url"] for row in read_status(status_path) if row.get("status") == "saved"}
    seen_failed = set()
    for row in read_status(status_path):
        url = row.get("url", "")
        if row.get("status") != "failed" or not url or url in seen_saved or url in seen_failed:
            continue
        failed_urls.append(url)
        seen_failed.add(url)
    write_url_list(output_path, failed_urls)
    return failed_urls


def wait_if_paused(pause_file: Path, poll_seconds: float) -> None:
    if not pause_file.exists():
        return
    print(f"Paused: {pause_file} exists. Delete it to continue.", flush=True)
    while pause_file.exists():
        time.sleep(max(1.0, poll_seconds))
    print("Pause released. Continuing batch.", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sequential batch runner for Kingboost game URLs")
    parser.add_argument("--urls-file", help="TXT file with one game URL per line")
    parser.add_argument("--output-dir", default="batch_results", help="Folder for Excel files and logs")
    parser.add_argument("--delay-between-games", type=float, default=20.0)
    parser.add_argument("--service-delay", type=float, default=2.5)
    parser.add_argument("--scroll-wait", type=int, default=900)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--game-retries", type=int, default=2, help="Retries for whole game pages on network/Cloudflare/timeouts")
    parser.add_argument("--retry-delay", type=float, default=60.0, help="Delay before retrying a failed game")
    parser.add_argument("--max-service-seconds", type=float, default=240.0)
    parser.add_argument("--pause-file", default="pause_batch.txt")
    parser.add_argument("--pause-poll", type=float, default=5.0)
    parser.add_argument("--start-at", type=int, default=1, help="1-based URL index to start from")
    parser.add_argument("--stop-after", type=int, help="Stop after this 1-based URL index")
    parser.add_argument("--skip-existing", action="store_true", help="Skip URLs already marked saved in this output dir")
    parser.add_argument("--retry-failed-from", help="Read failed URLs from an existing batch_status.csv and run only them")
    parser.add_argument("--write-failed-file", default="failed_urls.txt", help="Failed URL list written inside output dir")
    parser.add_argument("--make-failed-file-only", action="store_true", help="Only create failed URL list from --retry-failed-from")
    parser.add_argument("--service-limit", type=int)
    parser.add_argument("--discover-only", action="store_true")
    parser.add_argument("--no-headless", action="store_true")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    pause_file = Path(args.pause_file)

    urls_file = Path(args.urls_file) if args.urls_file else None
    urls = read_urls(urls_file) if urls_file else []
    if args.retry_failed_from:
        retry_status_path = Path(args.retry_failed_from)
        failed_file = output_dir / args.write_failed_file
        urls = build_failed_urls_from_status(retry_status_path, failed_file)
        print(f"Failed URL list: {failed_file.resolve()} ({len(urls)} URLs)", flush=True)
        if args.make_failed_file_only:
            return
    if not urls:
        raise SystemExit("No URLs found. Use --urls-file or --retry-failed-from.")

    status_path = output_dir / "batch_status.csv"
    scraper_path = Path(__file__).with_name("scrape_game_deep.py")
    saved_urls = {row["url"] for row in read_status(status_path) if row.get("status") == "saved"} if args.skip_existing else set()
    failed_urls_path = output_dir / args.write_failed_file
    permanent_failed_urls_path = output_dir / "permanent_failed_urls.txt"

    for index, url in enumerate(urls, 1):
        if index < args.start_at:
            continue
        if args.stop_after and index > args.stop_after:
            break
        if url in saved_urls:
            print(f"[{index}/{len(urls)}] SKIP saved {url}", flush=True)
            continue
        slug = slug_from_url(url)

        status = "failed"
        error_type = ""
        output_path = output_dir / f"{index:03d}_{slug}.xlsx"
        log_path = output_path.with_suffix(".log")
        error_path = output_path.with_suffix(".err")
        duration = 0.0

        for attempt in range(1, args.game_retries + 2):
            suffix = "" if attempt == 1 else f"_attempt_{attempt}"
            output_path = output_dir / f"{index:03d}_{slug}{suffix}.xlsx"
            log_path = output_path.with_suffix(".log")
            error_path = output_path.with_suffix(".err")

            started = datetime.now()
            print(f"[{index}/{len(urls)}] START attempt {attempt}/{args.game_retries + 1} {url}", flush=True)

            command = [
                sys.executable,
                "-u",
                str(scraper_path),
                "--game-url",
                url,
                "--output",
                str(output_path),
                "--delay",
                str(args.service_delay),
                "--scroll-wait",
                str(args.scroll_wait),
                "--timeout",
                str(args.timeout),
                "--retries",
                str(args.retries),
                "--max-service-seconds",
                str(args.max_service_seconds),
            ]
            if args.service_limit:
                command.extend(["--service-limit", str(args.service_limit)])
            if args.discover_only:
                command.append("--discover-only")
            if args.no_headless:
                command.append("--no-headless")

            env = os.environ.copy()
            env["PYTHONUTF8"] = "1"
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUNBUFFERED"] = "1"
            with log_path.open("w", encoding="utf-8") as out, error_path.open("w", encoding="utf-8") as err:
                result = subprocess.run(command, stdout=out, stderr=err, cwd=Path(__file__).parent, env=env)

            finished = datetime.now()
            duration = round((finished - started).total_seconds(), 1)
            stderr_text = read_text_if_exists(error_path)
            stdout_text = read_text_if_exists(log_path)
            error_type = "" if result.returncode == 0 and output_path.exists() else classify_error(stderr_text, stdout_text)
            status = "saved" if result.returncode == 0 and output_path.exists() else "failed"

            append_status(
                status_path,
                {
                    "order": index,
                    "url": url,
                    "status": status,
                    "attempt": attempt,
                    "error_type": error_type,
                    "started_at": started.isoformat(timespec="seconds"),
                    "finished_at": finished.isoformat(timespec="seconds"),
                    "duration_seconds": duration,
                    "output_file": output_path.resolve() if output_path.exists() else "",
                    "log_file": log_path.resolve(),
                    "error_file": error_path.resolve(),
                },
            )

            detail = f", error={error_type}" if error_type else ""
            print(f"[{index}/{len(urls)}] {status.upper()} attempt {attempt} in {duration}s{detail} -> {output_path}", flush=True)
            if status == "saved":
                break
            if attempt > args.game_retries or not is_retryable(error_type):
                break
            retry_wait = max(0.0, args.retry_delay * attempt)
            print(f"[{index}/{len(urls)}] retry in {retry_wait:.0f}s", flush=True)
            time.sleep(retry_wait)

        if status != "saved":
            target = permanent_failed_urls_path if not is_retryable(error_type) else failed_urls_path
            with target.open("a", encoding="utf-8") as handle:
                handle.write(url + "\n")

        wait_if_paused(pause_file, args.pause_poll)
        if index < len(urls):
            time.sleep(max(0, args.delay_between_games))

    print(f"Batch status: {status_path.resolve()}", flush=True)
    print(f"Retryable failed URLs: {failed_urls_path.resolve()}", flush=True)
    print(f"Permanent failed URLs: {permanent_failed_urls_path.resolve()}", flush=True)


if __name__ == "__main__":
    main()
