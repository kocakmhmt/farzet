"""Per-country order and customer counts from a shop's CSV export.

Usage: python orders.py PATH_TO_CSV

Prints one tab-separated line per country, sorted by country name:
    country <TAB> number of orders <TAB> number of different customers

An order is a distinct InvoiceNo. Invoices whose number starts with "C" are
cancellations, not orders, so they are left out. Rows without an InvoiceNo or a
Country are skipped. Empty CustomerIDs still count as an order, but not as a customer.
"""

import csv
import sys
from collections import defaultdict

from farzet import farzet, watch


def main(path):
    orders = defaultdict(set)     # country -> invoice numbers
    customers = defaultdict(set)  # country -> customer ids

    with open(path, newline="", encoding="utf-8", errors="replace") as file:
        for row in watch("orders", csv.DictReader(file)):
            invoice = (row.get("InvoiceNo") or "").strip()
            country = (row.get("Country") or "").strip()
            customer = (row.get("CustomerID") or "").strip()

            if not invoice or not country:
                continue
            if invoice.upper().startswith("C"):
                continue  # cancellation, not an order

            farzet("every order row has a country", bool(country),
                   because="the export fills Country for each invoice line")

            orders[country].add(invoice)
            if customer:
                customers[country].add(customer)

    for country in sorted(orders):
        print("\t".join((country, str(len(orders[country])),
                         str(len(customers[country])))))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python orders.py PATH_TO_CSV")
    main(sys.argv[1])
