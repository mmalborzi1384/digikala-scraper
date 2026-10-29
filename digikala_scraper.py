#!/usr/bin/env python3
"""
Digikala Multi-Product Price Scraper — Daemon Mode
===================================================
Runs continuously, scraping Digikala product prices at scheduled times daily.

Usage:
  python3 digikala_scraper.py -i products.csv -o output/result --times 8,14,20
  python3 digikala_scraper.py -i products.csv -o output/result --times 8.30,14.00,20.15
  python3 digikala_scraper.py -i products.csv -o output/result --times 8,14,20 --format both
  python3 digikala_scraper.py --stop
  python3 digikala_scraper.py --help

Input CSV format (columns: url, markup_percent):
  url,markup_percent
  https://www.digikala.com/product/dkp-20127115/,10
  https://www.digikala.com/product/dkp-12345678/,0

IMPORTANT: You can edit products.csv while the daemon is running!
The CSV is re-read at the start of each scrape cycle — no restart needed.

Requirements:
  pip install -r requirements.txt
  python3 -m playwright install chromium
"""

import argparse
import asyncio
import csv
import json
import os
import random
import signal
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.async_api import async_playwright


# ─────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────
RIAL_TO_TOMAN = 10

# Graceful shutdown flag
shutdown_requested = False


# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────
def rial_to_toman(rial: int | None) -> int | None:
    return rial // RIAL_TO_TOMAN if rial else None


def apply_markup(price: int | None, markup_percent: float) -> int | None:
    if price is None:
        return None
    return int(price + (price * markup_percent / 100))


def parse_times(times_str: str) -> list[tuple[int, int]]:
    """
    Parse a comma-separated list of times in 24h format.
    Supports both hour-only and HH.MM format.

    Examples:
      "8,14,20"     → [(8,0), (14,0), (20,0)]
      "8.30,14,20"  → [(8,30), (14,0), (20,0)]
      "11.43,21.11" → [(11,43), (21,11)]
    """
    times = []
    for part in times_str.split(","):
        part = part.strip()
        if not part:
            continue

        try:
            if "." in part:
                # HH.MM format
                pieces = part.split(".")
                h = int(pieces[0])
                m = int(pieces[1])
            else:
                # Hour-only format (backward compatible)
                h = int(part)
                m = 0

            if 0 <= h <= 23 and 0 <= m <= 59:
                times.append((h, m))
            else:
                print(f"⚠️  Warning: time '{part}' is out of range, skipping")
        except (ValueError, IndexError):
            print(f"⚠️  Warning: invalid time '{part}', skipping")

    # Remove duplicates and sort by hour then minute
    unique = sorted(set(times))
    return unique


def format_scheduled_times(scheduled_times: list[tuple[int, int]]) -> str:
    """Format scheduled times for display."""
    parts = []
    for h, m in scheduled_times:
        if m == 0:
            parts.append(f"{h:02d}:00")
        else:
            parts.append(f"{h:02d}:{m:02d}")
    return ", ".join(parts)


def read_input_csv(path: str) -> list[dict]:
    if not os.path.isfile(path):
        print(f"❌ Input file not found: {path}")
        sys.exit(1)

    entries = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if "url" not in (reader.fieldnames or []):
            print(f"❌ CSV must have a 'url' column. Found: {reader.fieldnames}")
            sys.exit(1)

        for i, row in enumerate(reader, start=2):
            url = row.get("url", "").strip()
            if not url or url.startswith("#"):
                continue
            markup_str = row.get("markup_percent", "0").strip()
            try:
                markup = float(markup_str) if markup_str else 0.0
            except ValueError:
                print(f"  ⚠️  Row {i}: invalid markup '{markup_str}', defaulting to 0")
                markup = 0.0
            entries.append({"url": url, "markup_percent": markup})

    return entries


def get_seconds_until_next(scheduled_times: list[tuple[int, int]]) -> float:
    """
    Calculate seconds until the next scheduled (hour, minute).
    Returns a positive float (minimum 30 seconds).
    """
    now = datetime.now()

    for h, m in sorted(scheduled_times):
        target = now.replace(hour=h, minute=m, second=0, microsecond=0)
        diff = (target - now).total_seconds()
        if diff > 30:  # At least 30s away to avoid rush
            return diff

    # All today's times have passed → wait until first one tomorrow
    h, m = sorted(scheduled_times)[0]
    tomorrow = now.date() + timedelta(days=1)
    target = datetime(tomorrow.year, tomorrow.month, tomorrow.day, h, m)
    return (target - now).total_seconds()


# ─────────────────────────────────────────────────────────────────────
# PID file management
# ─────────────────────────────────────────────────────────────────────
def write_pid_file(pid_path: str):
    """Write current PID to file."""
    with open(pid_path, "w") as f:
        f.write(str(os.getpid()))


def remove_pid_file(pid_path: str):
    """Remove PID file on exit."""
    try:
        if os.path.exists(pid_path):
            os.remove(pid_path)
    except OSError:
        pass


def read_pid_file(pid_path: str) -> int | None:
    """Read PID from file. Returns None if file doesn't exist or is invalid."""
    try:
        with open(pid_path, "r") as f:
            pid = int(f.read().strip())
        return pid
    except (FileNotFoundError, ValueError, PermissionError):
        return None


def stop_daemon(pid_path: str):
    """Send SIGTERM to the running daemon process."""
    pid = read_pid_file(pid_path)
    if pid is None:
        print("❌ No running daemon found (no PID file).")
        sys.exit(1)

    try:
        os.kill(pid, signal.SIGTERM)
        print(f"✅ Sent stop signal to daemon (PID {pid}).")
        # Wait briefly to confirm it stopped
        for _ in range(10):
            try:
                os.kill(pid, 0)  # Check if process still alive
                time.sleep(0.5)
            except ProcessLookupError:
                print(f"✅ Daemon (PID {pid}) stopped successfully.")
                return
        print(f"⚠️  Process {pid} may still be shutting down.")
    except ProcessLookupError:
        print(f"⚠️  PID {pid} is not running. Removing stale PID file.")
        remove_pid_file(pid_path)
    except PermissionError:
        print(f"❌ Permission denied to stop PID {pid}. Try with sudo.")
        sys.exit(1)


# ─────────────────────────────────────────────────────────────────────
# Output writers
# ─────────────────────────────────────────────────────────────────────
def save_json_output(output_path: str, data: dict):
    """Save results as JSON."""
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"       📄 JSON saved: {output_path}")


def save_csv_output(csv_path: str, all_results: list[dict]):
    """Save results as flat CSV (one row per variant)."""
    fieldnames = [
        "scrape_time",
        "product_name",
        "product_id",
        "markup_percent",
        "product_url",
        "color",
        "variant_id",
        "selling_price_toman",
        "adjusted_price_toman",
        "rrp_price_toman",
        "discount_percent",
        "variant_url",
    ]

    scrape_time = datetime.now(timezone.utc).isoformat()

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for result in all_results:
            product_name = result["product_name"]
            product_id = result["product_id"]
            markup = result["markup_percent"]
            product_url = result["url"]

            for v in result["variants"]:
                writer.writerow({
                    "scrape_time": scrape_time,
                    "product_name": product_name,
                    "product_id": product_id or "",
                    "markup_percent": markup,
                    "product_url": product_url,
                    "color": v["color"],
                    "variant_id": v["variant_id"] or "",
                    "selling_price_toman": v["selling_price_toman"] or "",
                    "adjusted_price_toman": v["adjusted_price_toman"] or "",
                    "rrp_price_toman": v["rrp_price_toman"] or "",
                    "discount_percent": v["discount_percent"] or "",
                    "variant_url": v["variant_url"],
                })

    print(f"       📄 CSV saved: {csv_path}")


# ─────────────────────────────────────────────────────────────────────
# Scraper
# ─────────────────────────────────────────────────────────────────────
async def scrape_single_product(page, url: str, markup_percent: float) -> dict:
    product_api_data = None

    async def on_response(response):
        nonlocal product_api_data
        if "api.digikala.com/v2/product/" in response.url:
            try:
                body = await response.json()
                if isinstance(body, dict) and "data" in body:
                    product_api_data = body["data"]
            except Exception:
                pass

    page.on("response", on_response)

    try:
        await page.goto(url, wait_until="networkidle", timeout=60000)
        await page.wait_for_timeout(3000)
    except Exception as e:
        page.remove_listener("response", on_response)
        raise RuntimeError(f"Failed to load page: {e}")

    product_name_el = await page.locator("h1").first.text_content()
    product_name = product_name_el.strip() if product_name_el else "Unknown"

    product_result = {
        "product_name": product_name,
        "product_id": None,
        "url": url,
        "markup_percent": markup_percent,
        "variants": [],
    }

    if product_api_data and "product" in product_api_data:
        product = product_api_data["product"]
        product_result["product_id"] = product.get("id")
        product_result["product_name"] = product.get("title", product_name)

        seen_colors = set()
        for v in product.get("variants", []):
            color = v.get("color", {})
            color_name = color.get("title", "?") if isinstance(color, dict) else str(color)

            # Keep only the first variant per color
            if color_name in seen_colors:
                continue
            seen_colors.add(color_name)

            price = v.get("price", {})
            selling_rial = price.get("selling_price") if isinstance(price, dict) else None
            rrp_rial = price.get("rrp_price") if isinstance(price, dict) else None
            discount_pct = price.get("discount") if isinstance(price, dict) else None

            selling_toman = rial_to_toman(selling_rial)
            rrp_toman = rial_to_toman(rrp_rial)
            adjusted_toman = apply_markup(selling_toman, markup_percent)

            product_result["variants"].append({
                "variant_id": v.get("id"),
                "color": color_name,
                "selling_price_toman": selling_toman,
                "adjusted_price_toman": adjusted_toman,
                "rrp_price_toman": rrp_toman,
                "discount_percent": discount_pct,
                "variant_url": (
                    f"https://www.digikala.com/product/dkp-{product_result['product_id']}/"
                    f"?product_id={product_result['product_id']}"
                    f"&variant_id={v.get('id')}"
                ),
            })

    page.remove_listener("response", on_response)
    return product_result


async def run_scrape_cycle(
    input_path: str,
    output_base: str,
    output_format: str,
    delay_min: float,
    delay_max: float,
) -> bool:
    """
    Run one full scrape cycle: read CSV, scrape all products, save output(s).
    CSV is re-read each cycle, so editing the input file takes effect immediately.
    Returns True on success, False on failure.
    """
    now_str = datetime.now().strftime("%H:%M:%S")
    print(f"\n[{now_str}] ⏰ Scheduled run triggered")

    # ── Read input (re-read every cycle — hot-reload!) ──────────
    try:
        entries = read_input_csv(input_path)
    except SystemExit:
        print(f"[{now_str}] ❌ Failed to read input file: {input_path}")
        return False

    if not entries:
        print(f"[{now_str}] ⚠️  No valid entries in {input_path}")
        return False

    print(f"[{now_str}] 📋 Loaded {len(entries)} product(s) from {input_path}")

    # ── Launch browser and scrape ──────────────────────────────
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
                locale="fa-IR",
                viewport={"width": 1920, "height": 1080},
            )
            page = await context.new_page()

            all_results = []
            errors = []

            for idx, entry in enumerate(entries, start=1):
                url = entry["url"]
                markup = entry["markup_percent"]
                print(f"[{now_str}] [{idx}/{len(entries)}] 🔍 {url}  (markup: {markup}%)")

                try:
                    result = await scrape_single_product(page, url, markup)
                    variant_count = len(result["variants"])
                    print(f"       ✅ {result['product_name'][:50]} — {variant_count} variant(s)")

                    for v in result["variants"]:
                        sell = f"{v['selling_price_toman']:,}" if v["selling_price_toman"] else "?"
                        adj = f"{v['adjusted_price_toman']:,}" if v["adjusted_price_toman"] else "?"
                        if markup != 0:
                            print(f"          {v['color']}: {sell} → {adj} تومان")
                        else:
                            print(f"          {v['color']}: {sell} تومان")

                    all_results.append(result)

                except Exception as e:
                    error_msg = f"{url}: {e}"
                    print(f"       ❌ Error: {error_msg}")
                    errors.append(error_msg)
                    traceback.print_exc()

                # ── Random delay between products (anti-ban) ────
                if idx < len(entries):
                    delay = random.uniform(delay_min, delay_max)
                    print(f"       ⏳ Waiting {delay:.1f}s before next product...")
                    await asyncio.sleep(delay)

            await browser.close()

    except Exception as e:
        print(f"[{now_str}] ❌ Browser error: {e}")
        traceback.print_exc()
        return False

    # ── Build output data ──────────────────────────────────────
    scrape_time = datetime.now(timezone.utc).isoformat()
    output_data = {
        "scrape_time": scrape_time,
        "total_products": len(entries),
        "successful": len(all_results),
        "failed": len(errors),
        "results": all_results,
    }
    if errors:
        output_data["errors"] = errors

    # ── Save output(s) ────────────────────────────────────────
    out_dir = os.path.dirname(output_base)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    if output_format in ("json", "both"):
        json_path = output_base if output_base.endswith(".json") else output_base + ".json"
        save_json_output(json_path, output_data)

    if output_format in ("csv", "both"):
        csv_path = output_base.replace(".json", "") if output_base.endswith(".json") else output_base
        if not csv_path.endswith(".csv"):
            csv_path += ".csv"
        save_csv_output(csv_path, all_results)

    print(f"[{now_str}] ✅ Scrape cycle complete")
    return True


# ─────────────────────────────────────────────────────────────────────
# Daemon loop
# ─────────────────────────────────────────────────────────────────────
async def daemon_loop(
    input_path: str,
    output_base: str,
    output_format: str,
    scheduled_times: list[tuple[int, int]],
    delay_min: float,
    delay_max: float,
    pid_path: str,
):
    """
    Main daemon loop. Sleeps until the next scheduled time, then runs.
    """
    hours_display = format_scheduled_times(scheduled_times)
    print(f"[*] Scraper daemon started (PID {os.getpid()}).")
    print(f"[*] Scheduled times: {hours_display}")
    print(f"[*] Delay between products: {delay_min:.0f}-{delay_max:.0f}s (random)")
    print(f"[*] Output format: {output_format}")
    print(f"[*] Input:  {input_path}")
    print(f"[*] Output: {output_base}")
    print(f"[*] PID file: {pid_path}")
    print(f"[*] TIP: Edit {input_path} while running — changes apply next cycle!")
    print(f"[*] Press Ctrl+C or run: python3 {os.path.basename(__file__)} --stop")
    print(f"[*] {'─' * 50}\n")

    # Write PID file
    write_pid_file(pid_path)

    # Track which times we've already run today
    last_run_date = None
    ran_times_today = set()

    try:
        while not shutdown_requested:
            now = datetime.now()
            today = now.date()

            # Reset tracking at midnight
            if last_run_date != today:
                last_run_date = today
                ran_times_today = set()

            # Check if current (hour, minute) matches any scheduled time
            current_time = (now.hour, now.minute)
            if current_time in scheduled_times and current_time not in ran_times_today:
                success = await run_scrape_cycle(
                    input_path, output_base, output_format,
                    delay_min, delay_max,
                )
                ran_times_today.add(current_time)
                status = "✅" if success else "❌"
                print(f"[*] {status} Cycle done. Sleeping until next scheduled time...\n")
            else:
                # Sleep until next scheduled time
                next_secs = get_seconds_until_next(scheduled_times)
                next_target = now + timedelta(seconds=next_secs)
                print(f"[*] 💤 Sleeping until {next_target.strftime('%H:%M:%S')} ({int(next_secs)}s)")

                # Sleep in small chunks for responsive shutdown
                slept = 0
                while slept < next_secs and not shutdown_requested:
                    chunk = min(30, next_secs - slept)
                    await asyncio.sleep(chunk)
                    slept += chunk

    finally:
        remove_pid_file(pid_path)
        print("[*] PID file cleaned up.")


# ─────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────
def main():
    global shutdown_requested

    parser = argparse.ArgumentParser(
        description="Digikala price scraper daemon — runs at scheduled times daily.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run daily at 8:00, 14:00, and 20:00
  python3 digikala_scraper.py -i products.csv -o output/result --times 8,14,20

  # Run at specific minutes: 11:43 and 21:11
  python3 digikala_scraper.py -i products.csv -o output/result --times 11.43,21.11

  # Mix formats: 8:00, 14:30, and 20:15
  python3 digikala_scraper.py -i products.csv -o output/result --times 8,14.30,20.15

  # Save as both JSON and CSV
  python3 digikala_scraper.py -i products.csv -o output/result --times 8,14,20 --format both

  # Save as CSV only
  python3 digikala_scraper.py -i products.csv -o output/result --times 8,14,20 --format csv

  # Stop the running daemon
  python3 digikala_scraper.py --stop
        """,
    )

    parser.add_argument(
        "-i", "--input",
        help="Path to input CSV (columns: url, markup_percent). Absolute or relative path.",
    )
    parser.add_argument(
        "-o", "--output",
        help='Output file base path. Extension is added based on --format. '
             'Example: "output/result" → output/result.json and/or output/result.csv',
    )
    parser.add_argument(
        "-t", "--times",
        help='Scheduled times in 24h format. Supports "HH" or "HH.MM". '
             'Example: "8,14,20" or "11.43,21.11" or "8,14.30,20.15"',
    )
    parser.add_argument(
        "-d", "--delay",
        default="1,6",
        help='Random delay between products in seconds. Format: "min,max" (default: "1,6").',
    )
    parser.add_argument(
        "-f", "--format",
        choices=["json", "csv", "both"],
        default="json",
        help='Output format: "json" (default), "csv", or "both".',
    )
    parser.add_argument(
        "--stop",
        action="store_true",
        help="Stop the running daemon and exit.",
    )
    parser.add_argument(
        "--pid-dir",
        default=None,
        help="Directory for the PID file (default: same as output directory).",
    )

    args = parser.parse_args()

    # ── Handle --stop ──────────────────────────────────────────
    if args.stop:
        # Find PID file in default location or provided --pid-dir
        if args.pid_dir:
            pid_path = os.path.join(args.pid_dir, "daemon.pid")
        else:
            # Try common locations
            candidates = ["output/daemon.pid", "daemon.pid", "./daemon.pid"]
            pid_path = None
            for c in candidates:
                if os.path.exists(c):
                    pid_path = os.path.abspath(c)
                    break
            if pid_path is None:
                print("❌ Cannot find daemon.pid. Is the daemon running?")
                print("   Try: python3 digikala_scraper.py --stop --pid-dir /path/to/output/")
                sys.exit(1)

        stop_daemon(pid_path)
        return

    # ── Validate required args for daemon mode ─────────────────
    if not args.input or not args.output or not args.times:
        parser.error("--input, --output, and --times are required (or use --stop)")

    # Parse scheduled times
    scheduled_times = parse_times(args.times)
    if not scheduled_times:
        print("❌ No valid scheduled times provided. Use --times 8,14,20 or --times 11.43,21.11")
        sys.exit(1)

    # Parse delay range
    try:
        delay_parts = args.delay.split(",")
        delay_min = float(delay_parts[0])
        delay_max = float(delay_parts[1]) if len(delay_parts) > 1 else delay_min
        if delay_min < 0 or delay_max < 0:
            raise ValueError("Delay must be non-negative")
        if delay_min > delay_max:
            delay_min, delay_max = delay_max, delay_min
    except (ValueError, IndexError):
        print(f"❌ Invalid delay format: '{args.delay}'. Use 'min,max' like '1,6'")
        sys.exit(1)

    # Resolve to absolute paths
    input_path = os.path.abspath(args.input)
    output_path = os.path.abspath(args.output)

    # PID file location
    if args.pid_dir:
        pid_dir = os.path.abspath(args.pid_dir)
    else:
        pid_dir = os.path.dirname(output_path)
    os.makedirs(pid_dir, exist_ok=True)
    pid_path = os.path.join(pid_dir, "daemon.pid")

    # Check if already running
    existing_pid = read_pid_file(pid_path)
    if existing_pid is not None:
        try:
            os.kill(existing_pid, 0)  # Check if process alive
            print(f"❌ Daemon already running (PID {existing_pid}).")
            print(f"   Stop it first: python3 digikala_scraper.py --stop")
            sys.exit(1)
        except ProcessLookupError:
            # Stale PID file, remove it
            print(f"⚠️  Removing stale PID file for dead PID {existing_pid}")
            remove_pid_file(pid_path)

    # Signal handlers for graceful shutdown
    def handle_signal(signum, frame):
        global shutdown_requested
        sig_name = signal.Signals(signum).name
        print(f"\n[*] ⚡ Received {sig_name}. Finishing current cycle and shutting down...")
        shutdown_requested = True

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    # Run the daemon
    try:
        asyncio.run(daemon_loop(
            input_path, output_path, args.format,
            scheduled_times, delay_min, delay_max, pid_path,
        ))
    except KeyboardInterrupt:
        print("\n[*] 👋 Stopped.")
    finally:
        remove_pid_file(pid_path)


if __name__ == "__main__":
    main()
