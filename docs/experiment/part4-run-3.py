"""Print per-UTC-day earthquake statistics from a USGS earthquake CSV.

Usage: python daily.py PATH_TO_CSV

Output: one line per UTC day, oldest first, tab-separated:
    YYYY-MM-DD <TAB> count <TAB> average magnitude (2 dp) <TAB> largest magnitude (2 dp)
No header line. Rows without a usable magnitude are skipped (counted on stderr).
"""

import csv
import sys

from farzet import farzet


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: daily.py PATH_TO_CSV\n")
        return 2

    # day -> [count, magnitude sum, magnitude max]; one pass, constant memory per day.
    days = {}
    skipped = 0

    with open(argv[1], newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            time_str = (row.get("time") or "").strip()
            mag_str = (row.get("mag") or "").strip()

            # Guess about the outside data: USGS times are UTC ("...Z").
            farzet("every earthquake time is UTC with a trailing Z",
                   time_str.endswith("Z"),
                   because="USGS feeds write times in UTC")

            # Guess about the outside data: every event carries a magnitude.
            has_mag = farzet("every earthquake has a magnitude",
                             mag_str != "",
                             because="USGS events carry mag; rare blanks are possible")
            if not has_mag:
                skipped += 1
                continue

            try:
                mag = float(mag_str)
            except ValueError:
                skipped += 1
                continue

            day = time_str[:10]  # YYYY-MM-DD, already UTC
            stats = days.get(day)
            if stats is None:
                days[day] = [1, mag, mag]
            else:
                stats[0] += 1
                stats[1] += mag
                if mag > stats[2]:
                    stats[2] = mag

    out = sys.stdout
    for day in sorted(days):
        count, total, largest = days[day]
        out.write("%s\t%d\t%.2f\t%.2f\n" % (day, count, total / count, largest))

    if skipped:
        sys.stderr.write("skipped %d row(s) without a usable magnitude\n" % skipped)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
