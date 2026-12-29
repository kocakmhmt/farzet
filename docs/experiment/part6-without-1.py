"""Summarise an online shop CSV export per country.

Usage: python orders.py [--json] PATH_TO_CSV

Prints one tab-separated line per country, sorted by country name:
    country <TAB> number of orders <TAB> number of different customers

With --json, prints a JSON list of objects instead, in the same order:
    [{"country": ..., "orders": ..., "customers": ...}, ...]

An order is a distinct InvoiceNo; a customer is a distinct non-empty CustomerID.
"""
import argparse
import csv
import json
from collections import defaultdict

from farzet import watch


def main(path, as_json=False):
    orders = defaultdict(set)     # country -> invoice numbers
    customers = defaultdict(set)  # country -> customer ids

    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        for row in watch("orders", csv.DictReader(f)):
            country = (row.get("Country") or "").strip()
            invoice = (row.get("InvoiceNo") or "").strip()
            customer = (row.get("CustomerID") or "").strip()
            if not country:
                continue
            if invoice:
                orders[country].add(invoice)
            if customer:
                customers[country].add(customer)

    countries = sorted(orders.keys() | customers.keys())
    if as_json:
        print(json.dumps([
            {
                "country": country,
                "orders": len(orders[country]),
                "customers": len(customers[country]),
            }
            for country in countries
        ], ensure_ascii=False, indent=2))
        return

    for country in countries:
        print(f"{country}\t{len(orders[country])}\t{len(customers[country])}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Summarise an online shop CSV export per country.")
    parser.add_argument("--json", action="store_true",
                        help="print a JSON list of objects instead of tab-separated lines")
    parser.add_argument("csv_path", metavar="CSV_PATH")
    args = parser.parse_args()
    main(args.csv_path, as_json=args.json)
