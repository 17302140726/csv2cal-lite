#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
csv2cal-lite — Turn any CSV of dates into a calendar file (.ics). Zero dependencies.

The problem: bill due dates, subscription renewals, content calendars and deadlines
all live in spreadsheets. Forget one = late fee / lost client. Online converters
force you to upload your billing data to a third-party server. This tool converts
locally, 100% offline, pure Python stdlib (Python 3.8+).

Lite edition includes:
- Header auto-detection (title/date/time/desc/location, English)
- Lenient date parsing: 2026-09-30, 2026/9/30, 09/30/2026, 20260930
- Timed events (row has HH:MM) and all-day events (no time column value)
- Automatic 24h VALARM reminder on every event
- Encoding auto-detection: UTF-8 first, then Excel's cp1252 / GB18030
- Delimiter auto-detection: comma / semicolon / tab
- Safe ICS escaping (commas, semicolons, backslashes, newlines)
- Bad-row isolation: unparseable rows are skipped and reported, never silent
- Exit codes: 0 = OK, 1 = some rows skipped (ICS still written), 2 = fatal error

The Pro edition (https://agentechip.com) adds: Chinese headers, --day-first
(EU date order), --strict CI mode, per-row alarm overrides, end-date/end-time
ranges, recurring events, and Outlook/Google import guides.

Usage:
  python3 csv2cal_lite.py --input events.csv --output calendar.ics
  python3 csv2cal_lite.py --input events.csv --preview 5

CSV header contract (first row, English, needs at least `title` and `date`):
  title,date[,time][,desc][,location]

Example:
  title,date,time,desc
  Pay rent,2026-09-30,,Transfer to landlord
  Client demo,2026-09-25,14:00,Video call with Acme team
  Subscription renewal,2026/10/01,,Notion annual plan
"""
import argparse
import csv
import datetime as _dt
import sys

HEADER_ALIASES = {
    "title": "title", "name": "title", "event": "title", "summary": "title",
    "date": "date", "due": "date", "due_date": "date", "day": "date",
    "time": "time", "start_time": "time",
    "desc": "desc", "description": "desc", "notes": "desc",
    "location": "location", "where": "location",
}


def read_rows(path):
    """Read CSV with encoding + delimiter auto-detection. Returns list of dicts."""
    raw = open(path, "rb").read()
    text = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "gb18030"):
        try:
            text = raw.decode(enc)
            break
        except (UnicodeDecodeError, LookupError):
            continue
    if text is None:
        raise ValueError("cannot decode file with utf-8/cp1252/gb18030")
    sample = text[:4096]
    delim = ","
    try:
        delim = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    except csv.Error:
        pass
    return list(csv.DictReader(text.splitlines(), delimiter=delim))


def parse_date(s):
    s = (s or "").strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%Y%m%d", "%d %b %Y", "%B %d, %Y"):
        try:
            return _dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_time(s):
    s = (s or "").strip().lower()
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p"):
        try:
            return _dt.datetime.strptime(s, fmt).time()
        except ValueError:
            continue
    return None


def ics_escape(s):
    return (s.replace("\\", "\\\\").replace(";", "\\;")
             .replace(",", "\\,").replace("\n", "\\n"))


def fold(line):
    """RFC5545 line folding at 75 octets."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode("utf-8")) > 73:
            out.append(cur)
            cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="CSV -> ICS calendar converter (lite)")
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", default="calendar.ics")
    ap.add_argument("--preview", type=int, default=0, metavar="N",
                    help="print first N parsed events, write nothing")
    args = ap.parse_args()

    try:
        rows = read_rows(args.input)
    except FileNotFoundError:
        print("ERROR: file not found: %s" % args.input, file=sys.stderr)
        sys.exit(2)
    except ValueError as e:
        print("ERROR: %s" % e, file=sys.stderr)
        sys.exit(2)

    if not rows:
        print("ERROR: no data rows in %s" % args.input, file=sys.stderr)
        sys.exit(2)

    # Map headers (case/space-insensitive) to canonical fields
    colmap = {}
    for k in rows[0].keys():
        if k is None:
            continue
        canon = HEADER_ALIASES.get(k.strip().lower().replace(" ", "_"))
        if canon and canon not in colmap.values():
            colmap[k] = canon
    if "title" not in colmap.values() or "date" not in colmap.values():
        print("ERROR: CSV needs at least a 'title' and a 'date' column. "
              "Found headers: %s" % list(rows[0].keys()), file=sys.stderr)
        sys.exit(2)

    events, skipped = [], []
    for i, row in enumerate(rows, start=2):  # row 1 = header
        get = lambda f: (row.get(next((k for k, v in colmap.items() if v == f), ""), "") or "").strip()
        title, date_s = get("title"), get("date")
        if not title or not date_s:
            skipped.append((i, "missing title or date")); continue
        d = parse_date(date_s)
        if d is None:
            skipped.append((i, "unparseable date %r" % date_s)); continue
        t = parse_time(get("time"))
        events.append({
            "title": title, "date": d, "time": t,
            "desc": get("desc"), "location": get("location"),
        })

    if args.preview:
        for e in events[:args.preview]:
            when = e["date"].isoformat() + (" " + e["time"].strftime("%H:%M") if e["time"] else " (all-day)")
            print("- %s | %s" % (when, e["title"]))
        print("%d event(s) parsed, %d row(s) skipped" % (len(events), len(skipped)))
        sys.exit(0)

    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0",
             "PRODID:-//csv2cal-lite//EN", "CALSCALE:GREGORIAN"]
    for n, e in enumerate(events, start=1):
        uid = "%s-csv2cal-%d@local" % (stamp, n)
        lines.append("BEGIN:VEVENT")
        lines.append(fold("UID:" + uid))
        lines.append(fold("DTSTAMP:" + stamp))
        if e["time"]:
            lines.append(fold("DTSTART:%sT%s00" % (e["date"].strftime("%Y%m%d"), e["time"].strftime("%H%M"))))
            end = (_dt.datetime.combine(e["date"], e["time"]) + _dt.timedelta(hours=1))
            lines.append(fold("DTEND:%sT%s00" % (end.strftime("%Y%m%d"), end.strftime("%H%M"))))
        else:
            lines.append(fold("DTSTART;VALUE=DATE:" + e["date"].strftime("%Y%m%d")))
        lines.append(fold("SUMMARY:" + ics_escape(e["title"])))
        if e["desc"]:
            lines.append(fold("DESCRIPTION:" + ics_escape(e["desc"])))
        if e["location"]:
            lines.append(fold("LOCATION:" + ics_escape(e["location"])))
        lines.append("BEGIN:VALARM")
        lines.append("TRIGGER:-PT1440M")
        lines.append("ACTION:DISPLAY")
        lines.append(fold("DESCRIPTION:" + ics_escape(e["title"])))
        lines.append("END:VALARM")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")

    with open(args.output, "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(lines) + "\r\n")

    print("OK: %d event(s) -> %s" % (len(events), args.output))
    for i, why in skipped:
        print("SKIPPED row %d: %s" % (i, why), file=sys.stderr)
    sys.exit(1 if skipped else 0)


if __name__ == "__main__":
    main()
