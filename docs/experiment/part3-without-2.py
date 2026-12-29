"""Summarise a USGS earthquake CSV per network: python strongest.py FILE.csv

Prints one tab-separated line per network, the busiest network first: network,
number of earthquakes, average magnitude, strongest magnitude, its place.
"""

import csv
import sys

from farzet import farzet


class Network:
    def __init__(self):
        self.count = 0
        self.mag_sum = 0.0
        self.mag_count = 0
        self.strongest = None  # (magnitude, place); the first row wins a tie


def clean(text):
    """Return the field on one line without tabs, or "" when it is missing."""
    return " ".join((text or "").split())


def summarise(rows):
    """Return a dict of Network by name, and the number of repeated ids."""
    networks = {}
    ids = set()
    repeats = 0

    for row in rows:
        # The feed can also carry quarry blasts, explosions and the like.
        if not farzet("every row in the file is an earthquake",
                      row["type"] == "earthquake",
                      because="all rows in sample.csv have type earthquake"):
            continue

        # Repeats are still counted, as in quakes.py, but main() warns.
        if not farzet("each earthquake appears only once in the file",
                      row["id"] not in ids,
                      because="id looks like a unique event id"):
            repeats += 1
        ids.add(row["id"])

        network = networks.setdefault(clean(row["net"]) or "(blank)", Network())
        network.count += 1

        # Without a magnitude it counts as an earthquake but not in the average.
        text = clean(row["mag"])
        if not farzet("every earthquake has a magnitude", text != "",
                      because="mag is filled in on every row of sample.csv"):
            continue
        mag = float(text)
        network.mag_sum += mag
        network.mag_count += 1
        if network.strongest is None or mag > network.strongest[0]:
            network.strongest = (mag, clean(row["place"]) or "n/a")

    return networks, repeats


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: strongest.py FILE.csv")
    try:
        with open(sys.argv[1], newline="", encoding="utf-8-sig") as file:
            networks, repeats = summarise(csv.DictReader(file))
    except OSError as error:
        sys.exit(f"strongest.py: {error}")

    if repeats:
        print(f"Warning: {repeats} rows repeat an earlier id", file=sys.stderr)
    for name, network in sorted(networks.items(),
                                key=lambda item: (-item[1].count, item[0])):
        average = strongest = place = "n/a"
        if network.strongest:
            average = f"{network.mag_sum / network.mag_count:.2f}"
            strongest = f"{network.strongest[0]:g}"
            place = network.strongest[1]
        print(name, network.count, average, strongest, place, sep="\t")


if __name__ == "__main__":
    main()
