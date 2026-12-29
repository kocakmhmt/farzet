"""Print one line per UTC day from a USGS earthquake CSV.

Output fields (tab-separated, no header, oldest day first):
  date (YYYY-MM-DD), number of earthquakes, average magnitude (2 decimals),
  largest magnitude (2 decimals).

Days whose rows have no usable magnitude print "NA" for the last two fields.
An event with no usable magnitude still counts toward the day's number of
earthquakes, but is left out of the average and the largest magnitude.
With --net CODE, only events whose net column equals CODE (case-insensitive,
e.g. "nc" or "ci") are counted.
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
        help="only count events from this network (the net column, e.g. nc)",
    )
    args = parser.parse_args(argv[1:])
    if args.net is not None:
        args.net = args.net.strip().lower()
    return args


def main(argv):
    args = parse_args(argv)

    path = args.path
    # day -> [count, magnitude_sum, magnitude_count, magnitude_max]
    days = {}

    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for line_no, row in enumerate(reader, start=2):
            time_text = (row.get("time") or "").strip()
            # Guess about the outside data: USGS writes UTC times with a Z suffix.
            if not farzet(
                "every time value is an ISO 8601 UTC timestamp",
                is_utc_iso_time(time_text),
                because="USGS CSV exports use ISO 8601 times in UTC with a Z suffix",
            ):
                print(f"line {line_no}: skipped, unusable time", file=sys.stderr)
                continue

            if args.net is not None:
                net_text = (row.get("net") or "").strip().lower()
                if net_text != args.net:
                    continue

            day = time_text[:10]  # UTC date, since the timestamp is in UTC
            entry = days.get(day)
            if entry is None:
                entry = [0, 0.0, 0, None]
                days[day] = entry
            entry[0] += 1

            # Some rows have no usable magnitude: they count as earthquakes but
            # are left out of the average and the largest magnitude.
            magnitude = parse_magnitude(row.get("mag"))
            if magnitude is None:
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
