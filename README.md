# csv2cal-lite

Turn any CSV of dates into a calendar file (`.ics`) — locally, offline, zero dependencies.

Bill due dates, subscription renewals, content calendars, deadlines — they all live in
spreadsheets. Forget one and you pay a late fee or lose a client. Online converters
make you upload your billing data to someone else's server. **This tool never touches
the network.** Pure Python stdlib, Python 3.8+.

## What it does

- **Header auto-detection** — `title`, `date`, `time`, `desc`, `location` (case-insensitive, common aliases like `due`/`name` work)
- **Lenient date parsing** — `2026-09-30`, `2026/9/30`, `09/30/2026`, `20260930`, `Sep 30 2026`, `September 30, 2026`
- **Timed & all-day events** — a row with `HH:MM` becomes a timed event; without a time it becomes an all-day event (perfect for bill due dates)
- **Automatic 24-hour reminder** (VALARM) on every event
- **Encoding auto-detection** — UTF-8, Excel's cp1252, and GB18030 (Chinese Excel exports) all read directly
- **Delimiter auto-detection** — comma, semicolon (European Excel), or tab
- **Safe ICS escaping** — commas/semicolons/newlines in descriptions won't corrupt the file
- **Bad-row isolation** — unparseable rows are skipped and *reported with row numbers*, never silently dropped
- **Exit codes** — `0` = clean, `1` = rows skipped (ICS still written, cron-friendly), `2` = fatal error

## Quick start

```bash
python3 csv2cal_lite.py --input events.csv --output calendar.ics
python3 csv2cal_lite.py --input events.csv --preview 5   # dry-run, prints parsed events
```

Example CSV:

```csv
title,date,time,desc
Pay rent,2026-09-30,,Transfer to landlord
Client demo,2026-09-25,14:00,Video call with Acme team
Subscription renewal,2026/10/01,,Notion annual plan
```

Import the `.ics` into Google Calendar (Settings → Import & export), Outlook, Apple
Calendar, or Thunderbird. Done — every deadline is now in your calendar with a
24-hour reminder.

## Cron-friendly

```cron
0 6 * * 1 python3 /path/csv2cal_lite.py --input this_week.csv --output week.ics || echo "check skipped rows" 
```

Exit code `1` means some rows were skipped — pipe it into your alerting.

---

## Pro edition

This is the free **lite** edition. The **Pro** edition ([CSV2Cal on Gumroad — $19](https://qiliang.gumroad.com/l/zguel)) adds:

- **Chinese headers** (标题/日期/时间/描述/地点) — for Chinese Excel exports
- `--day-first` EU date order (`30/09/2026`)
- `--strict` CI mode (any bad row = hard failure)
- Per-row alarm overrides (`alarm_hours` column) and `--no-alarm`
- End-date / end-time ranges for multi-day events
- Step-by-step import guides for Google / Outlook / Apple

More zero-dependency automation tools → <https://qiliang.gumroad.com>

## License

MIT
