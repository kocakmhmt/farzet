"""Summarise an online shop CSV export per country.

Usage: python orders.py PATH_TO_CSV

Prints one tab-separated line per country, sorted by country name:
    country <TAB> number of orders <TAB> number of different customers
No header line.
"""

import csv
import sys
from collections import defaultdict

from farzet import farzet, watch


def main(path):
    orders = defaultdict(set)     # country -> set of invoice numbers
    customers = defaultdict(set)  # country -> set of customer ids

    with open(path, newline="", encoding="utf-8", errors="replace") as file:
        for row in watch("orders", csv.DictReader(file)):
            invoice = (row["InvoiceNo"] or "").strip()
            country = (row["Country"] or "").strip()
            customer = (row["CustomerID"] or "").strip()

            # Invoice numbers starting with "C" are cancellations, not orders.
            if invoice.upper().startswith("C"):
                continue

            farzet("every row has an invoice number", invoice != "",
                   because="the export always fills InvoiceNo")

            orders[country].add(invoice)
            if customer:
                customers[country].add(customer)

    for country in sorted(orders):
        print(f"{country}\t{len(orders[country])}\t{len(customers[country])}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python orders.py PATH_TO_CSV")
    main(sys.argv[1])
