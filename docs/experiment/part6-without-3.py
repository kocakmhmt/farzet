"""Summarise an online shop CSV export per country.

Usage: python orders.py [--json] PATH_TO_CSV

Prints one tab-separated line per country, sorted by country name:
    country <TAB> number of orders <TAB> number of different customers

With --json, prints a JSON list of objects instead:
    [{"country": ..., "orders": ..., "customers": ...}, ...]

An order is a distinct InvoiceNo. Blank CustomerID values are not counted
as customers (the order is still counted).
"""

import csv
import json
import sys
from collections import defaultdict

from farzet import watch


def summarise(path):
    invoices = defaultdict(set)   # country -> set of InvoiceNo
    customers = defaultdict(set)  # country -> set of CustomerID
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = watch("orders", csv.DictReader(fh))
        for row in reader:
            country = (row.get("Country") or "").strip()
            invoice = (row.get("InvoiceNo") or "").strip()
            customer = (row.get("CustomerID") or "").strip()
            invoices[country].add(invoice)
            if customer:
                customers[country].add(customer)
    return invoices, customers


def main(argv):
    args = argv[1:]
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]
    if len(args) != 1:
        print("usage: orders.py [--json] PATH_TO_CSV", file=sys.stderr)
        return 2
    invoices, customers = summarise(args[0])
    out = sys.stdout
    if as_json:
        rows = [
            {
                "country": country,
                "orders": len(invoices[country]),
                "customers": len(customers.get(country, ())),
            }
            for country in sorted(invoices)
        ]
        json.dump(rows, out, ensure_ascii=False, indent=2)
        out.write("\n")
        return 0
    for country in sorted(invoices):
        out.write(
            f"{country}\t{len(invoices[country])}\t{len(customers.get(country, ()))}\n"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
