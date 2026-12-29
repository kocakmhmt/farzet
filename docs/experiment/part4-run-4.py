"""Print per-UTC-day earthquake statistics for a USGS earthquake CSV.

Usage: python daily.py PATH_TO_CSV

Output: one line per UTC day, oldest first, tab-separated:
    YYYY-MM-DD <TAB> count <TAB> average magnitude (2 decimals) <TAB> largest magnitude (2 decimals)
Events without a magnitude are skipped. No header is printed.
"""

import csv
import sys

from farzet import farzet


def main():
    if len(sys.argv) != 2:
        sys.stderr.write("usage: daily.py PATH_TO_CSV\n")
        return 2

    # day -> [count, magnitude sum, largest magnitude]
    days = {}

    with open(sys.argv[1], newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            time_text = row["time"]
            # USGS writes times in UTC with a trailing "Z"; the day is the first 10 chars.
            if not farzet("every event time is UTC with a Z suffix",
                          time_text.endswith("Z"),
                          because="USGS CSV timestamps are UTC"):
                sys.stderr.write("unexpected time format: %s\n" % time_text)
                return 1

            mag_text = (row.get("mag") or "").strip()
            if not farzet("every event has a magnitude",
                          mag_text != "",
                          because="the USGS feed leaves mag empty only for some events"):
                continue  # no magnitude: cannot contribute to the average or maximum

            mag = float(mag_text)
            day = time_text[:10]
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
        out.write("%s\t%d\t%.2f\t%.2f\n" % (day, count, total / count, largest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
