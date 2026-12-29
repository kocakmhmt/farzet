#!/usr/bin/env python3
"""Print yearly world CO2 totals and the top-emitting country for an OWID CO2 CSV.

Usage: python emissions.py path/to/owid-co2-data.csv

Output: one line per year, oldest first, tab-separated:
    year <TAB> total co2 (1 decimal) <TAB> country with the largest co2 that year
Only rows with an ISO code are treated as countries; OWID aggregates
(World, continents, income groups) have no ISO code and are skipped so they
are not counted twice. Rows with an empty co2 value are ignored.
"""
import csv
import math
import sys


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: emissions.py <owid-co2.csv>\n")
        return 2

    # year -> list of (co2 value, country name); kept per year only as needed.
    values = {}
    with open(argv[1], newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            iso = (row.get("iso_code") or "").strip()
            if not iso:
                continue
            raw = (row.get("co2") or "").strip()
            if not raw:
                continue
            try:
                year = int(row["year"])
                co2 = float(raw)
            except (KeyError, ValueError):
                continue
            values.setdefault(year, []).append((co2, row["country"]))

    out = sys.stdout
    for year in sorted(values):
        entries = values[year]
        total = math.fsum(v for v, _ in entries)
        # max() returns the first maximal item, so ties go to the earlier row.
        top_value, top_name = max(entries, key=lambda e: e[0])
        out.write("%d\t%.1f\t%s\n" % (year, total, top_name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
