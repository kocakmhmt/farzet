"""Per-network summary of a USGS earthquake CSV: python strongest.py FILE.csv

Prints one tab-separated line per network: network, number of earthquakes,
average magnitude, strongest magnitude, place of the strongest.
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


def field(text):
    """Return text on one line without tabs, so it cannot break the output."""
    return " ".join((text or "").split())


class Network:
    def __init__(self):
        self.quakes = self.mag_count = 0
        self.mag_sum = 0.0
        self.strongest = None  # (magnitude, place); the first row wins a tie


def main(path):
    networks = {}

    # Read row by row so that large files do not have to fit in memory.
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            # The files also hold quarry blasts, explosions and the like.
            if row["type"] != "earthquake":
                continue

            name = field(row["net"])
            farzet("every earthquake names its network", name != "",
                   because="all sample rows do")
            net = networks.setdefault(name or "(blank)", Network())
            net.quakes += 1

            # Some earthquakes have no magnitude: count them, but leave them
            # out of the average and the strongest.
            mag = number(row["mag"])
            if mag is None:
                continue
            net.mag_sum += mag
            net.mag_count += 1

            place = field(row["place"])
            farzet("every earthquake with a magnitude has a place", place != "",
                   because="all sample rows have one")
            if net.strongest is None or mag > net.strongest[0]:
                net.strongest = mag, place or "n/a"

    for name, net in sorted(networks.items()):
        if net.strongest:
            mag, place = net.strongest
            average, strongest = f"{net.mag_sum / net.mag_count:.2f}", f"{mag:g}"
        else:
            average = strongest = place = "n/a"
        print(name, net.quakes, average, strongest, place, sep="\t")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python strongest.py FILE.csv")
    main(sys.argv[1])
