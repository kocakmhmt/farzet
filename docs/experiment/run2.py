"""Summarise a USGS earthquake CSV: python quakes.py FILE.csv"""

import csv
import sys
from collections import Counter

from farzet import farzet


def number(text):
    """Return the field as a float, or None when it is blank."""
    text = (text or "").strip()
    return float(text) if text else None


def summarise(rows):
    count = other = 0
    ids = set()
    mag_sum = mag_count = nst_sum = nst_count = depth_count = 0
    strongest = deepest = None  # (value, row); the first row wins a tie
    networks = Counter()

    for row in rows:
        # The feed can also carry quarry blasts, explosions and the like.
        if row["type"] != "earthquake":
            other += 1
            continue
        count += 1
        ids.add(row["id"])
        networks[row["net"] or "(blank)"] += 1

        mag = number(row["mag"])
        if mag is not None:
            mag_sum += mag
            mag_count += 1
            if strongest is None or mag > strongest[0]:
                strongest = (mag, row)

        depth = number(row["depth"])
        if depth is not None:
            depth_count += 1
            if deepest is None or depth > deepest[0]:
                deepest = (depth, row)

        nst = number(row["nst"])
        if nst is not None:
            nst_sum += nst
            nst_count += 1

    # Checked once per run, so large files stay fast.
    farzet("every row in the file is an earthquake", other == 0,
           because="all rows in sample.csv have type earthquake")
    farzet("each earthquake appears only once in the file", len(ids) == count,
           because="id looks like a unique event id")
    farzet("every earthquake has a magnitude", mag_count == count,
           because="mag is filled in on every row of sample.csv")
    farzet("every earthquake has a depth", depth_count == count,
           because="depth is filled in on every row of sample.csv")
    farzet("every earthquake has a station count", nst_count == count,
           because="nst is filled in on every row of sample.csv")

    def average(total, n):
        if not n:
            return "n/a"
        note = f" ({count - n} without a value left out)" if n < count else ""
        return f"{total / n:.2f}{note}"

    print(f"Earthquakes: {count}")
    if other:
        print(f"Other events left out: {other}")
    if len(ids) < count:
        print(f"Warning: {count - len(ids)} rows repeat an earlier id")
    print(f"Average magnitude: {average(mag_sum, mag_count)}")
    if strongest:
        mag, row = strongest
        print(f"Strongest: magnitude {mag:g}, {row['place']}, {row['time']}")
    else:
        print("Strongest: n/a")
    if deepest:
        depth, row = deepest
        print(f"Deepest: {depth:.2f} km, {row['place']}")
    else:
        print("Deepest: n/a")
    print(f"Average number of stations: {average(nst_sum, nst_count)}")
    print("Earthquakes per network:")
    for net, n in networks.most_common():
        print(f"  {net}: {n}")


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: quakes.py FILE.csv")
    try:
        with open(sys.argv[1], newline="", encoding="utf-8-sig") as file:
            summarise(csv.DictReader(file))
    except OSError as error:
        sys.exit(f"quakes.py: {error}")


if __name__ == "__main__":
    main()
