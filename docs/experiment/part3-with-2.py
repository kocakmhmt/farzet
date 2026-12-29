"""Print per-network figures from a USGS earthquake CSV: python strongest.py FILE.csv

One tab-separated line per network, busiest first: network, number of
earthquakes, average magnitude, strongest magnitude, place of the strongest.
"""

import csv
import sys

from farzet import farzet


class Network:
    def __init__(self):
        self.count = 0
        self.mag_sum = 0.0
        self.mag_count = 0
        self.strongest = None
        self.place = ""


def collect(rows):
    networks = {}
    seen = set()
    for row in rows:
        # The feed also carries quarry blasts, explosions and the like.
        if row["type"] != "earthquake":
            continue

        # Repeats are left out, so no earthquake is counted twice.
        if not farzet("each earthquake id appears on only one row of the file",
                      row["id"] not in seen,
                      because="id looks like a unique event id"):
            continue
        seen.add(row["id"])

        name = row["net"].strip()
        farzet("every earthquake names its network", name != "",
               because="net is filled in on every row of sample.csv")
        net = networks.setdefault(name or "(blank)", Network())
        net.count += 1

        # Some earthquakes have no magnitude: they count, but are not averaged.
        text = row["mag"].strip()
        if not text:
            continue
        mag = float(text)
        net.mag_sum += mag
        net.mag_count += 1
        if net.strongest is None or mag > net.strongest:  # first wins a tie
            net.strongest = mag
            net.place = row["place"]
    return networks


def report(networks):
    for name, net in sorted(networks.items(), key=lambda i: (-i[1].count, i[0])):
        average = strongest = place = "n/a"
        if net.mag_count:
            average = f"{net.mag_sum / net.mag_count:.2f}"
            strongest = f"{net.strongest:g}"
            place = " ".join(net.place.split())  # no stray tabs or newlines
            if not farzet("the strongest earthquake of a network has a place",
                          place != "",
                          because="place is filled in on every row of sample.csv"):
                place = "n/a"
        print(name, net.count, average, strongest, place, sep="\t")


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: strongest.py FILE.csv")
    try:
        with open(sys.argv[1], newline="", encoding="utf-8-sig") as file:
            networks = collect(csv.DictReader(file))
    except OSError as error:
        sys.exit(f"strongest.py: {error}")
    report(networks)


if __name__ == "__main__":
    main()
