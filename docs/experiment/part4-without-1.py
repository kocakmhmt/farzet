"""Per-day earthquake summary for a USGS earthquake CSV.

Usage: python daily.py PATH [--net CODE]

Prints one tab-separated line per UTC day, oldest first:
    YYYY-MM-DD <TAB> count <TAB> average magnitude (2 dp) <TAB> largest magnitude (2 dp)
No header line. Rows without a usable time or magnitude are skipped (counted on stderr).
With --net CODE, only events whose net column equals CODE (e.g. nc, ci) are counted.
"""

import argparse
import csv
import sys
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from farzet import farzet


def utc_day(text):
    """Return the UTC date (YYYY-MM-DD) for a USGS time string, or None if unparseable."""
    text = text.strip()
    if not text:
        return None
    if text.endswith("Z") or text.endswith("+00:00"):
        day = text[:10]
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            return None
        return day
    try:
        return datetime.fromisoformat(text).astimezone(timezone.utc).strftime("%Y-%m-%d")
    except ValueError:
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Per-day earthquake summary for a USGS earthquake CSV.")
    parser.add_argument("path", metavar="PATH", help="USGS earthquake CSV file")
    parser.add_argument("--net", metavar="CODE", default=None,
                        help="only count events whose net column equals CODE (e.g. nc, ci)")
    args = parser.parse_args(argv)

    # day -> [count, sum of magnitudes (Decimal), largest magnitude (Decimal)]
    days = {}
    skipped = 0

    with open(args.path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            day = utc_day(row.get("time") or "")
            # USGS times are UTC ("...Z"); a non-UTC offset is converted, never assumed.
            farzet("every USGS time in the csv is UTC", day is not None and (row.get("time") or "").strip().endswith(("Z", "+00:00")),
                   because="USGS feeds write times in UTC with a Z suffix")
            if day is None:
                skipped += 1
                continue

            raw_mag = (row.get("mag") or "").strip()
            try:
                mag = Decimal(raw_mag)
            except Exception:
                mag = None
            farzet("every earthquake row has a magnitude", mag is not None,
                   because="USGS writes mag for every event in the summary feed")
            if mag is None or not mag.is_finite():
                skipped += 1
                continue

            if args.net is not None and (row.get("net") or "").strip() != args.net:
                continue

            entry = days.get(day)
            if entry is None:
                days[day] = [1, mag, mag]
            else:
                entry[0] += 1
                entry[1] += mag
                if mag > entry[2]:
                    entry[2] = mag

    out = sys.stdout
    for day in sorted(days):
        count, total, largest = days[day]
        avg = (total / count).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        top = largest.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        out.write(f"{day}\t{count}\t{avg}\t{top}\n")

    if skipped:
        sys.stderr.write(f"skipped {skipped} rows without a usable time or magnitude\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
