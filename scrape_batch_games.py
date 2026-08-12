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


STATUS_COLUMNS = [
    "order",
    "url",
    "status",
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
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line not in seen:
            urls.append(line)
            seen.add(line)
    return urls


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


def append_status(path: Path, row: dict[str, object]) -> None:
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=STATUS_COLUMNS)
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def wait_if_paused(pause_file: Path, poll_seconds: float) -> None:
    if not pause_file.exists():
        return
    print(f"Paused: {pause_file} exists. Delete it to continue.", flush=True)
    while pause_file.exists():
        time.sleep(max(1.0, poll_seconds))
    print("Pause released. Continuing batch.", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sequential batch runner for Kingboost game URLs")
    parser.add_argument("--urls-file", required=True, help="TXT file with one game URL per line")
    parser.add_argument("--output-dir", default="batch_results", help="Folder for Excel files and logs")
    parser.add_argument("--delay-between-games", type=float, default=20.0)
    parser.add_argument("--service-delay", type=float, default=2.5)
    parser.add_argument("--scroll-wait", type=int, default=900)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--max-service-seconds", type=float, default=240.0)
    parser.add_argument("--pause-file", default="pause_batch.txt")
    parser.add_argument("--pause-poll", type=float, default=5.0)
    parser.add_argument("--start-at", type=int, default=1, help="1-based URL index to start from")
    parser.add_argument("--stop-after", type=int, help="Stop after this 1-based URL index")
    parser.add_argument("--service-limit", type=int)
    parser.add_argument("--discover-only", action="store_true")
    parser.add_argument("--no-headless", action="store_true")
    args = parser.parse_args()

    urls_file = Path(args.urls_file)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    pause_file = Path(args.pause_file)

    urls = read_urls(urls_file)
    if not urls:
        raise SystemExit(f"No URLs found in {urls_file}")

    status_path = output_dir / "batch_status.csv"
    scraper_path = Path(__file__).with_name("scrape_game_deep.py")

    for index, url in enumerate(urls, 1):
        if index < args.start_at:
            continue
        if args.stop_after and index > args.stop_after:
            break
        slug = slug_from_url(url)
        output_path = unique_path(output_dir, f"{index:03d}_{slug}", ".xlsx")
        log_path = output_path.with_suffix(".log")
        error_path = output_path.with_suffix(".err")

        started = datetime.now()
        print(f"[{index}/{len(urls)}] START {url}", flush=True)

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
        with log_path.open("w", encoding="utf-8") as out, error_path.open("w", encoding="utf-8") as err:
            result = subprocess.run(command, stdout=out, stderr=err, cwd=Path(__file__).parent, env=env)

        finished = datetime.now()
        duration = round((finished - started).total_seconds(), 1)
        status = "saved" if result.returncode == 0 and output_path.exists() else "failed"

        append_status(
            status_path,
            {
                "order": index,
                "url": url,
                "status": status,
                "started_at": started.isoformat(timespec="seconds"),
                "finished_at": finished.isoformat(timespec="seconds"),
                "duration_seconds": duration,
                "output_file": output_path.resolve() if output_path.exists() else "",
                "log_file": log_path.resolve(),
                "error_file": error_path.resolve(),
            },
        )

        print(f"[{index}/{len(urls)}] {status.upper()} in {duration}s -> {output_path}", flush=True)
        wait_if_paused(pause_file, args.pause_poll)
        if index < len(urls):
            time.sleep(max(0, args.delay_between_games))

    print(f"Batch status: {status_path.resolve()}", flush=True)


if __name__ == "__main__":
    main()
