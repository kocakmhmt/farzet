#!/usr/bin/env python3
"""Print yearly CO2 totals and top emitter from an Our World in Data CO2 CSV.

Usage: python emissions.py path/to/co2.csv

Output, one line per year, oldest first, tab-separated, no header:
    year <TAB> total co2 of all countries (1 decimal) <TAB> largest emitter's name

Aggregate rows (World, continents, income groups, etc.) are skipped: they have
no ISO code, or an OWID_ pseudo-code (e.g. OWID_INTL_TRA for international
transport). Rows with an empty co2 value are ignored.
"""
import csv
import math
import sys
from collections import defaultdict


def is_country(row):
    code = (row.get("iso_code") or "").strip()
    return bool(code) and not code.startswith("OWID_")


def main(argv):
    if len(argv) != 2:
        print("usage: emissions.py <co2.csv>", file=sys.stderr)
        return 2

    values = defaultdict(list)  # year -> [(co2, country)]
    with open(argv[1], newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not is_country(row):
                continue
            raw = (row.get("co2") or "").strip()
            if not raw:
                continue
            try:
                co2 = float(raw)
                year = int(row["year"])
            except (TypeError, ValueError):
                continue
            values[year].append((co2, row["country"]))

    out = []
    for year in sorted(values):
        entries = values[year]
        total = math.fsum(v for v, _ in entries)
        # max() returns the first maximal entry, so ties resolve to file order.
        top_name = max(entries, key=lambda e: e[0])[1]
        out.append(f"{year}\t{total:.1f}\t{top_name}")

    if out:
        sys.stdout.write("\n".join(out) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
