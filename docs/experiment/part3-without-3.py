"""Per-network earthquake summary of a USGS CSV: python strongest.py FILE.csv

Prints one tab-separated line per network, busiest first: network, number of
earthquakes, average magnitude, strongest magnitude, place of the strongest.
Anything left out is reported on stderr.
"""
import csv
import math
import sys

from farzet import farzet


def number(text):
    """Return text as a float, or None if it is blank or not a finite number."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


class Network:
    def __init__(self):
        self.count = 0  # all earthquakes, with or without a magnitude
        self.measured = 0  # those with a magnitude
        self.total = 0.0
        self.strongest = None
        self.place = None

    def add(self, mag, place):
        self.count += 1
        if mag is None:
            return
        self.measured += 1
        self.total += mag
        if self.strongest is None or mag > self.strongest:  # first one wins ties
            self.strongest, self.place = mag, place

    def fields(self):
        if not self.measured:
            return str(self.count), "n/a", "n/a", "n/a"
        # Collapse whitespace so a place can never break the line format.
        place = " ".join((self.place or "").split()) or "n/a"
        average = f"{self.total / self.measured:.2f}"
        return str(self.count), average, f"{self.strongest:g}", place


def summarise(rows):
    networks = {}
    other_events = 0
    for row in rows:
        if not farzet("every row in the file is an earthquake",
                      row["type"] == "earthquake",
                      because="all sample.csv rows have type earthquake"):
            other_events += 1
            continue

        mag = number(row["mag"])
        farzet("every earthquake has a magnitude", mag is not None,
               because="all sample.csv rows have one")
        farzet("every earthquake has a place", bool(row["place"]),
               because="all sample.csv rows have one")

        networks.setdefault(row["net"] or "(none)", Network()).add(mag, row["place"])
    return networks, other_events


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: strongest.py FILE.csv")
    try:
        with open(sys.argv[1], newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            missing = {"net", "mag", "place", "type"} - set(reader.fieldnames or ())
            if missing:
                sys.exit(f"missing columns: {', '.join(sorted(missing))}")
            networks, other_events = summarise(reader)
    except OSError as e:
        sys.exit(f"cannot read file: {e}")

    for name, net in sorted(networks.items(), key=lambda kv: (-kv[1].count, kv[0])):
        print(name, *net.fields(), sep="\t")

    if other_events:
        print(f"Other events left out (blasts etc.): {other_events}", file=sys.stderr)
    unmeasured = sum(net.count - net.measured for net in networks.values())
    if unmeasured:
        print(f"Earthquakes counted but without a magnitude: {unmeasured}",
              file=sys.stderr)


if __name__ == "__main__":
    main()
