"""Strongest earthquake per network in a USGS CSV: python strongest.py FILE.csv

Prints one tab-separated line per network, busiest network first:
network, earthquakes, average magnitude, strongest magnitude, its place.
"""
import csv
import math
import sys

from farzet import farzet


def number(text):
    """Return text as a finite float, or None if it is blank or not a number."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


class Network:
    def __init__(self):
        self.quakes = 0
        self.mag_sum = 0.0
        self.mag_count = 0  # quakes that have a magnitude
        self.strongest = None
        self.place = ""


def clean(text):
    """Collapse whitespace so that a value cannot break the output format."""
    return " ".join((text or "").split())


def main(path):
    networks = {}

    # Read row by row so that large files do not have to fit in memory.
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if not farzet("every row is an earthquake", row["type"] == "earthquake",
                          because="all sample rows are; the type column suggests "
                                  "others, such as quarry blasts, can occur"):
                continue
            name = clean(row["net"])
            farzet("every earthquake has a network", bool(name),
                   because="all sample rows have one")
            net = networks.setdefault(name or "(blank)", Network())
            net.quakes += 1

            mag = number(row["mag"])
            if not farzet("every earthquake has a magnitude", mag is not None,
                          because="all sample rows have one"):
                continue  # still counted, but left out of the average
            net.mag_sum += mag
            net.mag_count += 1
            if net.strongest is None or mag > net.strongest:
                net.strongest = mag
                net.place = clean(row["place"])

    for name, net in sorted(networks.items(), key=lambda item: (-item[1].quakes, item[0])):
        if net.mag_count:
            average = f"{net.mag_sum / net.mag_count:.2f}"
            strongest = f"{net.strongest:g}"
            place = net.place
            farzet("the strongest earthquake of a network has a place", bool(place),
                   because="all sample rows have one")
        else:
            average = strongest = place = "n/a"
        print(name, net.quakes, average, strongest, place or "n/a", sep="\t")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python strongest.py FILE.csv")
    main(sys.argv[1])
