#!/usr/bin/env python3
"""Print per-year CO2 totals and the top-emitting country from an OWID CO2 CSV.

Usage: emissions.py path/to/owid-co2-data.csv

Output: one line per year, oldest first, tab-separated:
    year <TAB> total co2 of all countries (1 decimal) <TAB> top country name

Aggregate rows (World, continents, income groups) are skipped: OWID gives
them no ISO code, or an "OWID_" code, so they are not counted as countries.
Rows with an empty co2 value are ignored. The file is streamed, so large
inputs are not loaded into memory.
"""
import csv
import sys


def is_country(row):
    code = (row.get("iso_code") or "").strip()
    return bool(code) and not code.startswith("OWID_")


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: emissions.py <owid_co2_csv>\n")
        return 2

    # year -> [total, top_country, top_value]
    years = {}
    with open(argv[1], newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            if not is_country(row):
                continue
            raw = (row.get("co2") or "").strip()
            if not raw:
                continue
            try:
                value = float(raw)
                year = int(row["year"])
            except (TypeError, ValueError):
                continue
            entry = years.get(year)
            if entry is None:
                entry = [0.0, None, None]
                years[year] = entry
            entry[0] += value
            if entry[2] is None or value > entry[2]:
                entry[1] = row["country"]
                entry[2] = value

    out = sys.stdout
    for year in sorted(years):
        total, top, _ = years[year]
        if top is None:
            continue
        out.write(f"{year}\t{total:.1f}\t{top}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
