"""Per-day earthquake summary for a USGS earthquake CSV.

Usage: python daily.py PATH [--json]

Prints one tab-separated line per UTC day, oldest first:
    YYYY-MM-DD <TAB> count <TAB> average magnitude (2 dp) <TAB> largest magnitude (2 dp)
No header line. With --json, prints a JSON list of objects instead:
    [{"date": "YYYY-MM-DD", "count": 5, "average_magnitude": 1.56, "largest_magnitude": 2.15}, ...]
Rows without a usable time or magnitude are skipped (counted on stderr).
"""

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from farzet import farzet, watch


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
    parser.add_argument("path", metavar="PATH")
    parser.add_argument("--json", action="store_true", help="print a JSON list of objects instead of tab-separated lines")
    args = parser.parse_args(argv)

    # day -> [count, sum of magnitudes (Decimal), largest magnitude (Decimal)]
    days = {}
    skipped = 0

    with open(args.path, newline="", encoding="utf-8") as fh:
        reader = watch("earthquakes", csv.DictReader(fh))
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
            # Real rows can have an empty or non-numeric mag; those are skipped below.
            if mag is None or not mag.is_finite():
                skipped += 1
                continue

            entry = days.get(day)
            if entry is None:
                days[day] = [1, mag, mag]
            else:
                entry[0] += 1
                entry[1] += mag
                if mag > entry[2]:
                    entry[2] = mag

    summary = []
    for day in sorted(days):
        count, total, largest = days[day]
        avg = (total / count).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        top = largest.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        summary.append((day, count, avg, top))

    out = sys.stdout
    if args.json:
        # Floats hold the same 2-dp values; JSON has no Decimal type.
        json.dump(
            [
                {"date": day, "count": count, "average_magnitude": float(avg), "largest_magnitude": float(top)}
                for day, count, avg, top in summary
            ],
            out,
        )
        out.write("\n")
    else:
        for day, count, avg, top in summary:
            out.write(f"{day}\t{count}\t{avg}\t{top}\n")

    if skipped:
        sys.stderr.write(f"skipped {skipped} rows without a usable time or magnitude\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
