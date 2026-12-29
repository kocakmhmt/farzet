"""Summarise an online shop CSV export per country.

Usage: python orders.py PATH_TO_CSV

Prints one tab-separated line per country, sorted by country name:
    country <TAB> number of orders <TAB> number of different customers

An order is a distinct InvoiceNo. Blank CustomerID values are not counted
as customers (the order is still counted).
"""

import csv
import sys
from collections import defaultdict


def summarise(path):
    invoices = defaultdict(set)   # country -> set of InvoiceNo
    customers = defaultdict(set)  # country -> set of CustomerID
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            country = (row.get("Country") or "").strip()
            invoice = (row.get("InvoiceNo") or "").strip()
            customer = (row.get("CustomerID") or "").strip()
            invoices[country].add(invoice)
            if customer:
                customers[country].add(customer)
    return invoices, customers


def main(argv):
    if len(argv) != 2:
        print("usage: orders.py PATH_TO_CSV", file=sys.stderr)
        return 2
    invoices, customers = summarise(argv[1])
    out = sys.stdout
    for country in sorted(invoices):
        out.write(
            f"{country}\t{len(invoices[country])}\t{len(customers.get(country, ()))}\n"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
