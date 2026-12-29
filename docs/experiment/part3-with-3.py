"""Strongest earthquake per network in a USGS CSV: python strongest.py FILE.csv

Prints one tab-separated line per network, busiest first: network, number of
earthquakes, average magnitude, strongest magnitude, place of the strongest.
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


def field(text):
    """Return text on one line without tabs, or n/a if it is blank."""
    return " ".join((text or "").split()) or "n/a"


class Network:
    def __init__(self):
        self.count = 0      # all earthquakes, with or without a magnitude
        self.measured = 0   # those with a magnitude
        self.total = 0.0
        self.strongest = None
        self.place = None

    def add(self, mag, place):
        self.count += 1
        if mag is None:
            return
        self.measured += 1
        self.total += mag
        if self.strongest is None or mag > self.strongest:
            self.strongest, self.place = mag, place


def summarise(rows):
    networks = {}
    for row in rows:
        # The file also lists quarry blasts, explosions and the like.
        if row["type"] != "earthquake":
            continue

        farzet("every earthquake names its network", bool(row["net"]),
               because="all sample.csv rows have net")
        farzet("every earthquake has a place", bool(row["place"]),
               because="all sample.csv rows have one")

        mag = number(row["mag"])  # some earthquakes have none
        if mag is not None and not farzet(
                "every magnitude given is between -5 and 10", -5 <= mag <= 10,
                because="real magnitudes are; others would be placeholders"):
            mag = None

        networks.setdefault(field(row["net"]), Network()).add(mag, row["place"])
    return networks


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: strongest.py FILE.csv")
    try:
        with open(sys.argv[1], newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            missing = {"net", "mag", "place", "type"} - set(reader.fieldnames or ())
            if missing:
                sys.exit(f"missing columns: {', '.join(sorted(missing))}")
            networks = summarise(reader)
    except OSError as e:
        sys.exit(f"cannot read file: {e}")

    for name, net in sorted(networks.items(), key=lambda item: (-item[1].count, item[0])):
        if net.measured:
            average, strongest = f"{net.total / net.measured:.2f}", f"{net.strongest:g}"
        else:
            average = strongest = "n/a"
        print(name, net.count, average, strongest, field(net.place), sep="\t")


if __name__ == "__main__":
    main()
