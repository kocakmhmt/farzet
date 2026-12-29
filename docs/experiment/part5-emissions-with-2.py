"""Print yearly CO2 totals and the top emitting country for an Our World in Data CO2 CSV.

Usage: python emissions.py path/to/owid-co2-data.csv

Output: one line per year, oldest first, tab-separated:
    year <TAB> total co2 of all countries (1 decimal) <TAB> top country name
No header line.

Rows without an iso_code are aggregates (World, continents, income groups);
they are skipped so they are not double counted. Rows with an empty co2 value
contribute nothing.
"""

import csv
import sys
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from farzet import farzet, watch


def main(path):
    totals = {}   # year -> Decimal sum of co2
    top = {}      # year -> (co2 Decimal, country name)

    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for row in watch("co2 rows", reader):
            # Aggregates such as "World" or "Asia" have no ISO code.
            code = (row.get("iso_code") or "").strip()
            is_country = bool(code)
            farzet("every iso_code is a 3-letter code", not code or len(code) == 3,
                   because="OWID uses ISO 3166-1 alpha-3 codes and leaves the field empty for aggregates")
            if not is_country:
                continue

            raw = (row.get("co2") or "").strip()
            if not raw:
                continue
            try:
                value = Decimal(raw)
            except InvalidOperation:
                continue

            year = int(row["year"])
            name = row["country"]

            totals[year] = totals.get(year, Decimal(0)) + value

            # Largest emitter; ties go to the alphabetically first name.
            best = top.get(year)
            if best is None or value > best[0] or (value == best[0] and name < best[1]):
                top[year] = (value, name)

    for year in sorted(totals):
        total = totals[year].quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        print(f"{year}\t{total}\t{top[year][1]}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python emissions.py <owid-co2-csv>")
    main(sys.argv[1])
