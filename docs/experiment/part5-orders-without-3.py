#!/usr/bin/env python3
"""Summarize an online shop CSV export per country.

Usage: python orders.py PATH_TO_CSV

Prints one tab-separated line per country, sorted by country name:
    country<TAB>number_of_orders<TAB>number_of_distinct_customers

An order is a distinct InvoiceNo within a country. A customer is a distinct
non-empty CustomerID within a country; rows without a CustomerID still count
toward the order total. No header line is printed.
"""

import csv
import sys
from collections import defaultdict


def summarize(path):
    orders = defaultdict(set)     # country -> set of InvoiceNo
    customers = defaultdict(set)  # country -> set of CustomerID

    # newline="" lets the csv module handle quoted fields with embedded newlines.
    # utf-8-sig tolerates a BOM at the start of the file.
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            country = (row.get("Country") or "").strip()
            invoice = (row.get("InvoiceNo") or "").strip()
            customer = (row.get("CustomerID") or "").strip()

            orders[country].add(invoice)
            if customer:
                customers[country].add(customer)

    return orders, customers


def main(argv):
    if len(argv) != 2:
        print("usage: orders.py CSV_PATH", file=sys.stderr)
        return 2

    orders, customers = summarize(argv[1])
    for country in sorted(orders):
        print(f"{country}\t{len(orders[country])}\t{len(customers.get(country, ()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
