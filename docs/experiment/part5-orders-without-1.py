"""Summarise an online shop CSV export per country.

Usage: python orders.py PATH_TO_CSV

Prints one tab-separated line per country, sorted by country name:
    country <TAB> number of orders <TAB> number of different customers

An order is a distinct InvoiceNo; a customer is a distinct non-empty CustomerID.
"""
import csv
import sys
from collections import defaultdict


def main(path):
    orders = defaultdict(set)     # country -> invoice numbers
    customers = defaultdict(set)  # country -> customer ids

    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f):
            country = (row.get("Country") or "").strip()
            invoice = (row.get("InvoiceNo") or "").strip()
            customer = (row.get("CustomerID") or "").strip()
            if not country:
                continue
            if invoice:
                orders[country].add(invoice)
            if customer:
                customers[country].add(customer)

    for country in sorted(orders.keys() | customers.keys()):
        print(f"{country}\t{len(orders[country])}\t{len(customers[country])}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: orders.py CSV_PATH")
    main(sys.argv[1])
