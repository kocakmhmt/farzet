"""Print one line per UTC day from a USGS earthquake CSV.

Output fields (tab-separated, no header, oldest day first):
  date (YYYY-MM-DD), number of earthquakes, average magnitude (2 decimals),
  largest magnitude (2 decimals).

Days whose rows have no usable magnitude print "NA" for the last two fields.
With --net CODE, only events whose net column equals CODE are counted.
Streams the file row by row; memory grows only with the number of distinct days.
"""

import argparse
import csv
import sys

from farzet import farzet


def parse_magnitude(text):
    """Return the magnitude as a float, or None when missing or not a number."""
    if text is None or text.strip() == "":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def is_utc_iso_time(text):
    """Cheap shape check for a USGS time such as 2026-12-29T12:47:15.140Z."""
    return (
        len(text) >= 20
        and text[4] == "-"
        and text[7] == "-"
        and text[10] == "T"
        and text.endswith("Z")
    )


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Print one line per UTC day from a USGS earthquake CSV."
    )
    parser.add_argument("path", help="path to the USGS CSV file")
    parser.add_argument(
        "--net",
        metavar="CODE",
        default=None,
        help="only count events whose net column equals CODE (e.g. ci, nc)",
    )
    return parser.parse_args(argv[1:])


def main(argv):
    args = parse_args(argv)
    path = args.path
    net = args.net.strip() if args.net is not None else None
    # day -> [count, magnitude_sum, magnitude_count, magnitude_max]
    days = {}

    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for line_no, row in enumerate(reader, start=2):
            if net is not None and (row.get("net") or "").strip() != net:
                continue

            time_text = (row.get("time") or "").strip()
            # Guess about the outside data: USGS writes UTC times with a Z suffix.
            if not farzet(
                "every time value is an ISO 8601 UTC timestamp",
                is_utc_iso_time(time_text),
                because="USGS CSV exports use ISO 8601 times in UTC with a Z suffix",
            ):
                print(f"line {line_no}: skipped, unusable time", file=sys.stderr)
                continue

            day = time_text[:10]  # UTC date, since the timestamp is in UTC
            entry = days.get(day)
            if entry is None:
                entry = [0, 0.0, 0, None]
                days[day] = entry
            entry[0] += 1

            magnitude = parse_magnitude(row.get("mag"))
            # Guess about the outside data: every earthquake row has a magnitude.
            if not farzet(
                "every earthquake row has a numeric magnitude",
                magnitude is not None,
                because="USGS reports a magnitude for every event in this feed",
            ):
                continue

            entry[1] += magnitude
            entry[2] += 1
            if entry[3] is None or magnitude > entry[3]:
                entry[3] = magnitude

    out = sys.stdout
    for day in sorted(days):
        count, total, mag_count, mag_max = days[day]
        if mag_count:
            average = f"{total / mag_count:.2f}"
            largest = f"{mag_max:.2f}"
        else:
            average = "NA"
            largest = "NA"
        out.write(f"{day}\t{count}\t{average}\t{largest}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
