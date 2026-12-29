"""Print yearly world CO2 totals and the top-emitting country for each year.

Usage: python emissions.py path/to/owid-co2-data.csv

Output: one line per year, oldest first, tab-separated:
    year <TAB> total co2 of all countries (1 decimal) <TAB> top emitter name
"""

import csv
import sys

from farzet import farzet, watch


def main(path):
    totals = {}   # year -> sum of co2 over country rows
    top = {}      # year -> (co2, country name) of the largest emitter

    with open(path, newline="", encoding="utf-8") as file:
        for row in watch("co2 rows", csv.DictReader(file)):
            # OWID aggregates (World, continents, income groups, "International
            # transport", ...) have an empty iso_code. They are not countries
            # and would double-count, so they are skipped.
            if not row["iso_code"].strip():
                continue

            raw = row["co2"].strip()
            if raw == "":
                # Missing co2 for this country-year: nothing to add.
                continue
            co2 = float(raw)
            farzet("country co2 values are not negative",
                   co2 >= 0,
                   because="emissions are measured as amounts emitted")

            year = int(row["year"])
            totals[year] = totals.get(year, 0.0) + co2

            if year not in top or co2 > top[year][0]:
                top[year] = (co2, row["country"])

    for year in sorted(totals):
        name = top[year][1] if year in top else ""
        print("%d\t%.1f\t%s" % (year, totals[year], name))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python emissions.py FILE.csv")
    main(sys.argv[1])
