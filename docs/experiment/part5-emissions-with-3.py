#!/usr/bin/env python3
"""Print yearly world CO2 totals and the top-emitting country per year.

Usage: python emissions.py path/to/owid-co2-data.csv

Output: one line per year, oldest first, tab-separated:
    year <TAB> total co2 (1 decimal) <TAB> country with the largest co2 that year
No header line.

Aggregate rows (World, continents, income groups) are skipped: they have an
empty iso_code or an OWID_ code, and counting them would double the total.
Rows with an empty co2 value are left out of both the total and the ranking.
"""
import csv
import sys

from farzet import farzet, watch


def is_country(row):
    iso = (row.get("iso_code") or "").strip()
    return iso != "" and not iso.startswith("OWID_")


def main(path):
    totals = {}   # year -> sum of co2
    leaders = {}  # year -> (co2, country) of the largest emitter so far

    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in watch("co2 rows", reader):
            if not is_country(row):
                continue
            raw = (row.get("co2") or "").strip()
            if raw == "":
                continue
            year = int(row["year"])
            co2 = float(raw)
            farzet("co2 values are numbers, not negative",
                   co2 >= 0, because="OWID reports emissions as non-negative")
            totals[year] = totals.get(year, 0.0) + co2
            best = leaders.get(year)
            if best is None or co2 > best[0]:
                leaders[year] = (co2, row["country"])

    for year in sorted(totals):
        name = leaders[year][1] if year in leaders else ""
        print("%d\t%.1f\t%s" % (year, totals[year], name))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.stderr.write("usage: emissions.py CSV_PATH\n")
        sys.exit(2)
    main(sys.argv[1])
