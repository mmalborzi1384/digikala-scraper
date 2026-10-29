# 🔍 Digikala Price Scraper

Automated price scraper for [Digikala.com](https://www.digikala.com). Runs as a daemon on a schedule, scraping product prices daily at your chosen times. Supports JSON and CSV output with markup/discount calculations.

---

## 📋 Table of Contents

- [⚡ Quick Start (Non-Technical)](#-quick-start-non-technical)
- [How It Works](#-how-it-works)
- [Input File Format](#-input-file-format)
- [Command Reference](#-command-reference)
- [Stopping the Daemon](#-stopping-the-daemon)
- [Editing Products While Running](#-editing-products-while-running)
- [Output Formats](#-output-formats)
- [Time Formats](#-time-formats)
- [Setting Up as a Service](#-setting-up-as-a-service)
- [Project Structure](#-project-structure)

---

## ⚡ Quick Start (Non-Technical)

### First-Time Setup (do this ONCE)

**Step 1: Install Python**
- Download from https://python.org
- During install, check **"Add Python to PATH"** ✅

**Step 2: Install Playwright** (open terminal/PowerShell and type):
```
pip install -r requirements.txt
python -m playwright install chromium
```

**Step 3: Start the scraper**

| Your system | What to do |
|---|---|
| **Windows VPS** | Right-click `start.bat` → **Run as Administrator** |
| **Linux VPS** | Open terminal, type: `sudo bash start.sh` |

That's it! The scraper is now running as a **background service**.

### Daily Use

- ✅ **You don't need to do anything** — it runs automatically
- ✅ **You can close the terminal/PowerShell** — it keeps running
- ✅ **You can restart the VPS** — it starts again automatically
- ✅ **To add products** — just edit `products.csv` and save (no restart needed!)

### What Happens When You Close Terminal?

| How you started it | Close terminal → |
|---|---|
| Via `start.bat` / `start.sh` (service mode) | **Keeps running** ✅ |
| By typing `python3 digikala_scraper.py` directly | **It stops** ❌ |

**Always use `start.bat` (Windows) or `start.sh` (Linux) for production!**

---

## 🔄 How It Works

1. The program starts and runs as a **daemon** (background service)
2. It sleeps until the next scheduled time
3. At the scheduled time, it:
   - Reads `products.csv` (fresh every time — edits take effect immediately)
   - Opens a headless browser (invisible, no window pops up)
   - Visits each product URL on Digikala
   - Captures prices from Digikala's API
   - Applies your markup percentage
   - Saves results to JSON and/or CSV
4. Repeats daily

---

## 📝 Input File Format

The input is a CSV file called `products.csv` with two columns:

| Column | Required | Description |
|--------|----------|-------------|
| `url` | ✅ Yes | Full Digikala product URL |
| `markup_percent` | ❌ No | Percentage to add to price (default: 0) |

### Example `products.csv`

```csv
url,markup_percent
https://www.digikala.com/product/dkp-20127115/,10
https://www.digikala.com/product/dkp-12345678/,0
https://www.digikala.com/product/dkp-99999999/,5
```

### Rules

- Lines starting with `#` are comments (ignored)
- Empty lines are ignored
- `markup_percent` is optional — defaults to `0` if missing
- You can have as many products as you want
- **You can edit this file while the daemon is running!**

---

## 📖 Command Reference

### Start the Daemon

```bash
python3 digikala_scraper.py -i INPUT -o OUTPUT -t TIMES [options]
```

| Flag | Required | Description |
|------|----------|-------------|
| `-i, --input` | ✅ Yes | Path to input CSV file |
| `-o, --output` | ✅ Yes | Output file path (extension added automatically) |
| `-t, --times` | ✅ Yes | Scheduled times (see [Time Formats](#time-formats)) |
| `-d, --delay` | ❌ No | Delay between products: `min,max` seconds (default: `1,6`) |
| `-f, --format` | ❌ No | Output format: `json` (default), `csv`, or `both` |
| `--stop` | ❌ No | Stop the running daemon |
| `--pid-dir` | ❌ No | Directory for PID file (default: output directory) |

### Examples

```bash
# Basic: scrape at 8:00, 14:00, 20:00 → JSON output
python3 digikala_scraper.py -i products.csv -o output/result --times 8,14,20

# Specific minutes: scrape at 11:43 and 21:11
python3 digikala_scraper.py -i products.csv -o output/result --times 11.43,21.11

# Mixed times: 8:00, 14:30, and 20:15
python3 digikala_scraper.py -i products.csv -o output/result --times 8,14.30,20.15

# CSV output only
python3 digikala_scraper.py -i products.csv -o output/result --times 8,14,20 -f csv

# Both JSON and CSV
python3 digikala_scraper.py -i products.csv -o output/result --times 8,14,20 -f both

# Custom delay (3 to 10 seconds between products)
python3 digikala_scraper.py -i products.csv -o output/result --times 8,14,20 -d 3,10

# Absolute paths (recommended for production/VPS)
python3 digikala_scraper.py -i /home/user/digikala-scraper/products.csv -o /home/user/digikala-scraper/output/result --times 8,14,20
```

---

## 🛑 Stopping the Daemon

### Windows VPS

| Method | How |
|---|---|
| **Double-click** | `scripts\stop.ps1` |
| **Command** | `python digikala_scraper.py --stop` |
| **From PowerShell** | `Stop-ScheduledTask -TaskName "DigikalaScraper"` |

### Linux VPS

| Method | How |
|---|---|
| **Double-click** | `bash scripts/kill.sh` |
| **Command** | `python3 digikala_scraper.py --stop` |
| **From terminal** | `sudo systemctl stop digikala-scraper` |

---

## ✏️ Editing Products While Running

**You do NOT need to stop the daemon to add/remove products!**

The CSV file is re-read at the start of every scrape cycle. Simply:

1. Open `products.csv` in any text editor (Notepad, nano, vim, etc.)
2. Add new product URLs:
   ```
   https://www.digikala.com/product/dkp-NEWID/,5
   ```
3. Remove or comment out lines you no longer need:
   ```
   # https://www.digikala.com/product/dkp-OLDID/,0
   ```
4. Save the file

The changes will take effect at the next scheduled scrape time.

---

## 📊 Output Formats

### JSON Output (`--format json`)

Produces a structured JSON file with full data:

```json
{
  "scrape_time": "2026-07-19T19:01:50+00:00",
  "total_products": 2,
  "successful": 2,
  "failed": 0,
  "results": [
    {
      "product_name": "iPhone 17...",
      "product_id": 20127115,
      "markup_percent": 10,
      "variants": [
        {
          "variant_id": 74434346,
          "color": "مشکی",
          "selling_price_toman": 282500000,
          "adjusted_price_toman": 310750000,
          "rrp_price_toman": 282500000,
          "discount_percent": null
        }
      ]
    }
  ]
}
```

### CSV Output (`--format csv`)

Produces a flat CSV file (one row per variant), easy to open in Excel:

| scrape_time | product_name | product_id | markup_percent | product_url | color | variant_id | selling_price_toman | adjusted_price_toman | rrp_price_toman | discount_percent | variant_url |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-07-19T19:01:50+00:00 | iPhone 17... | 20127115 | 10.0 | https://... | مشکی | 74434346 | 282500000 | 310750000 | 282500000 | | https://... |

---

## ⏰ Time Formats

The `--times` flag supports two formats:

| Format | Example | Meaning |
|--------|---------|---------|
| `HH` | `8` | 8:00 AM |
| `HH.MM` | `11.43` | 11:43 AM |
| `HH.MM` | `21.11` | 9:11 PM |
| Mixed | `8,14.30,20.15` | 8:00, 14:30, and 20:15 |

Rules:
- Use **dots** (.) to separate hours and minutes
- Use **commas** (,) to separate multiple times
- Hours are in 24h format (0-23)
- Minutes are 0-59

---

## ⚙️ Setting Up as a Service (Recommended)

Running as a service means the scraper:
- ✅ Starts automatically on boot
- ✅ Restarts if it crashes
- ✅ Keeps running when you close terminal

### Windows VPS

```
Right-click start.bat → Run as Administrator
```

Or manually:
```
powershell -ExecutionPolicy Bypass -File scripts\setup_task.ps1
```

### Linux VPS

```
sudo bash start.sh
```

Or manually:
```
sudo bash scripts/setup_service.sh
```

### Manage the Service

**Windows:**
```powershell
Get-ScheduledTask -TaskName "DigikalaScraper"    # Check status
Stop-ScheduledTask  -TaskName "DigikalaScraper"   # Stop
Start-ScheduledTask -TaskName "DigikalaScraper"   # Start
```

**Linux:**
```bash
sudo systemctl status  digikala-scraper    # Check status
sudo systemctl stop    digikala-scraper    # Stop
sudo systemctl restart digikala-scraper    # Restart
journalctl -u digikala-scraper -f          # View live logs
```

---

## 📁 Project Structure

```
digikala-scraper/
├── digikala_scraper.py   # Main scraper script (entry point)
├── products.csv          # Input: your product URLs + markup
├── requirements.txt      # Python dependencies
├── start.bat             # Windows: double-click to install & run
├── start.sh              # Linux: sudo bash to install & run
├── .gitignore            # Git ignore rules
├── README.md             # This help file
├── output/               # Output directory (JSON/CSV results)
│   └── .gitkeep
└── scripts/
    ├── setup_service.sh  # Linux: install as systemd service
    ├── setup_task.ps1    # Windows: install as scheduled task
    ├── kill.sh           # Linux: stop the daemon
    └── stop.ps1          # Windows: stop the daemon
```

---

## 🛠️ For Developers

- **Single-file design**: All logic in `digikala_scraper.py` for easy deployment
- **Absolute paths**: Always resolved internally — use relative or absolute paths
- **PID file**: Written to output directory for process management
- **Signal handling**: SIGTERM and SIGINT for graceful shutdown
- **Hot-reload CSV**: Input file is re-read every scrape cycle
- **Anti-ban**: Random delays between product scrapes (default 1-6s)

### Adding a New Output Format

1. Add a new `save_*_output()` function in the main script
2. Add the format name to the `--format` choices
3. Add a branch in `run_scrape_cycle()` to call it

### Modifying Scrape Behavior

- **Browser settings**: Edit the `browser.new_context()` call
- **API detection**: Modify the `on_response` handler URL pattern
- **Price logic**: Edit `rial_to_toman()` or `apply_markup()`

---

## ❓ Troubleshooting

| Problem | Solution |
|---------|----------|
| `No module named playwright` | Run: `pip install -r requirements.txt` |
| `Executable not found` | Run: `python -m playwright install chromium` |
| `Input file not found` | Check the path — use absolute paths |
| `Daemon already running` | Stop it first: `python3 digikala_scraper.py --stop` |
| `Stale PID file` | Delete `output/daemon.pid` and try again |
| Scraper not triggering | Check your `--times` format — use 24h clock |
| Terminal closed, scraper stopped | Use `start.bat` / `start.sh` instead of running directly |
| Permission denied (Linux) | Use `sudo` for service commands |
