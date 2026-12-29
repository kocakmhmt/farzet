"""Summarise a USGS earthquake CSV: python quakes.py FILE.csv"""
import csv
import math
import sys
from collections import Counter

from farzet import farzet


def number(text):
    """Return text as a float, or None if it is blank or not a finite number."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


class Average:
    def __init__(self):
        self.total = 0.0
        self.count = 0
        self.missing = 0

    def add(self, value):
        if value is None:
            self.missing += 1
        else:
            self.total += value
            self.count += 1

    def describe(self, digits):
        text = f"{self.total / self.count:.{digits}f}" if self.count else "n/a"
        if self.missing:
            text += f" ({self.missing} without a value left out)"
        return text


def summarise(rows):
    count = other_events = 0
    mags, stations = Average(), Average()
    strongest = deepest = None  # (value, row)
    networks = Counter()

    for row in rows:
        if not farzet("every row in the file is an earthquake",
                      row["type"] == "earthquake",
                      because="all sample.csv rows have type earthquake"):
            other_events += 1
            continue

        count += 1
        networks[row["net"] or "(none)"] += 1
        mag, depth, nst = (number(row[k]) for k in ("mag", "depth", "nst"))

        farzet("every earthquake has a magnitude", mag is not None,
               because="all sample.csv rows have one")
        farzet("every earthquake has a depth", depth is not None,
               because="all sample.csv rows have one")
        farzet("every earthquake has a station count", nst is not None,
               because="all sample.csv rows have nst")

        mags.add(mag)
        stations.add(nst)
        if mag is not None and (strongest is None or mag > strongest[0]):
            strongest = mag, row
        if depth is not None and (deepest is None or depth > deepest[0]):
            deepest = depth, row

    print(f"Earthquakes: {count}")
    if other_events:
        print(f"Other events left out (blasts etc.): {other_events}")
    print(f"Average magnitude: {mags.describe(2)}")
    if strongest:
        mag, row = strongest
        print(f"Strongest: M {mag:g}, {row['place']}, {row['time']}")
    else:
        print("Strongest: n/a")
    if deepest:
        depth, row = deepest
        print(f"Deepest: {depth:.1f} km, {row['place']}")
    else:
        print("Deepest: n/a")
    print(f"Average number of stations: {stations.describe(1)}")
    print("Earthquakes per network:")
    for net, n in networks.most_common():
        print(f"  {net}: {n}")


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: quakes.py FILE.csv")
    try:
        with open(sys.argv[1], newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            needed = {"time", "place", "type", "net", "mag", "depth", "nst"}
            missing = needed - set(reader.fieldnames or ())
            if missing:
                sys.exit(f"missing columns: {', '.join(sorted(missing))}")
            summarise(reader)
    except OSError as e:
        sys.exit(f"cannot read file: {e}")


if __name__ == "__main__":
    main()
