"""Print a per-UTC-day summary of a USGS earthquake CSV.

Output: one line per UTC day, oldest first, tab-separated:
    date (YYYY-MM-DD) <TAB> count <TAB> mean magnitude (2 dp) <TAB> max magnitude (2 dp)
Rows without a time or magnitude are skipped.
"""

import csv
import sys
from datetime import datetime, timezone

from farzet import farzet


def parse_utc(text):
    # USGS writes times like 2026-12-29T12:47:15.140Z; Python 3.9 needs +00:00 instead of Z.
    dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def summarize(path):
    # day -> [count, magnitude sum, magnitude max]
    days = {}
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            time_text = (row.get("time") or "").strip()
            mag_text = (row.get("mag") or "").strip()

            farzet("every event has a magnitude", bool(mag_text),
                   because="USGS feeds list a magnitude for every event")
            if not time_text or not mag_text:
                continue

            farzet("every event time is in UTC", time_text.endswith("Z"),
                   because="USGS writes event times in UTC with a Z suffix")
            day = parse_utc(time_text).date().isoformat()
            mag = float(mag_text)

            entry = days.get(day)
            if entry is None:
                days[day] = [1, mag, mag]
            else:
                entry[0] += 1
                entry[1] += mag
                if mag > entry[2]:
                    entry[2] = mag
    return days


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: daily.py EARTHQUAKES.csv\n")
        return 2
    days = summarize(argv[1])
    out = sys.stdout
    for day in sorted(days):
        count, total, largest = days[day]
        out.write("%s\t%d\t%.2f\t%.2f\n" % (day, count, total / count, largest))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
