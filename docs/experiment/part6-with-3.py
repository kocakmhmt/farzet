"""Summarise an online shop CSV export per country.

Usage: python orders.py [--json] PATH_TO_CSV

Prints one tab-separated line per country, sorted by country name:
    country <TAB> number of orders <TAB> number of different customers

With --json, prints the same data as a JSON list of objects, sorted by
country name, with the keys "country", "orders" and "customers".

An order is a distinct InvoiceNo. Blank CustomerID values are not counted
as customers (the order is still counted).
"""

import argparse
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
    parser = argparse.ArgumentParser(
        prog="orders.py",
        description="Summarise an online shop CSV export per country.",
    )
    parser.add_argument("--json", action="store_true",
                        help="print a JSON list of objects instead of TSV lines")
    parser.add_argument("path", metavar="PATH_TO_CSV")
    args = parser.parse_args(argv[1:])
    invoices, customers = summarise(args.path)
    rows = [
        (country, len(invoices[country]), len(customers.get(country, ())))
        for country in sorted(invoices)
    ]
    out = sys.stdout
    if args.json:
        data = [
            {"country": country, "orders": orders, "customers": people}
            for country, orders, people in rows
        ]
        out.write(json.dumps(data, indent=2) + "\n")
    else:
        for country, orders, people in rows:
            out.write(f"{country}\t{orders}\t{people}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
