"""Summarise a USGS earthquake CSV: python quakes.py FILE.csv"""
import csv
import math
import sys
from collections import Counter

from farzet import farzet


def number(text):
    """Return text as a finite float, or None if it is blank or not a number."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def mean(total, count):
    return f"{total / count:.2f} (from {count} with a value)" if count else "n/a"


def main(path):
    quakes = other = 0
    mag_sum = mag_count = nst_sum = nst_count = 0
    strongest = deepest = None  # (value, row)
    networks = Counter()

    # Read row by row so that large files do not have to fit in memory.
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if not farzet("every row is an earthquake", row["type"] == "earthquake",
                          because="all sample rows are; the type column suggests "
                                  "others, such as quarry blasts, can occur"):
                other += 1
                continue
            quakes += 1
            networks[row["net"] or "(blank)"] += 1

            mag = number(row["mag"])
            if farzet("every earthquake has a magnitude", mag is not None,
                      because="all sample rows have one"):
                mag_sum += mag
                mag_count += 1
                if strongest is None or mag > strongest[0]:
                    strongest = mag, row

            depth = number(row["depth"])
            if farzet("every earthquake has a depth", depth is not None,
                      because="all sample rows have one"):
                if deepest is None or depth > deepest[0]:
                    deepest = depth, row

            nst = number(row["nst"])
            if farzet("every earthquake has a station count", nst is not None,
                      because="all sample rows have one"):
                nst_sum += nst
                nst_count += 1

    print(f"Earthquakes: {quakes}")
    if other:
        print(f"Other events skipped: {other}")
    print(f"Average magnitude: {mean(mag_sum, mag_count)}")
    if strongest:
        mag, row = strongest
        print(f"Strongest: M {mag:g}, {row['place']}, {row['time']}")
    else:
        print("Strongest: n/a")
    if deepest:
        depth, row = deepest
        print(f"Deepest: {depth:g} km, {row['place']}")
    else:
        print("Deepest: n/a")
    print(f"Average stations (nst): {mean(nst_sum, nst_count)}")
    print("Earthquakes per network:")
    for net, count in networks.most_common():
        print(f"  {net}: {count}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python quakes.py FILE.csv")
    main(sys.argv[1])
