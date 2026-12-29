"""Count orders and distinct customers per country in an online shop CSV export.

Usage: python orders.py PATH_TO_CSV

Prints one line per country, sorted by country name:
    country<TAB>number of orders<TAB>number of different customers
No header line.

Rules:
- An order is a distinct InvoiceNo. Rows with a blank InvoiceNo are skipped.
- Invoice numbers starting with "C" are cancellations, not orders, so they
  are not counted as orders. Their customers are not counted either.
- A customer is a distinct CustomerID. Blank CustomerID values are not counted.
"""

import csv
import sys
from collections import defaultdict

from farzet import farzet, watch


def main(path):
    orders = defaultdict(set)     # country -> set of InvoiceNo
    customers = defaultdict(set)  # country -> set of CustomerID

    with open(path, newline="", encoding="utf-8-sig", errors="replace") as file:
        for row in watch("orders", csv.DictReader(file)):
            invoice = (row.get("InvoiceNo") or "").strip()
            country = (row.get("Country") or "").strip()
            customer = (row.get("CustomerID") or "").strip()

            if not invoice:
                continue
            if invoice.startswith("C"):
                continue

            orders[country].add(invoice)
            if customer:
                customers[country].add(customer)

    for country in sorted(orders):
        print("\t".join([country, str(len(orders[country])), str(len(customers[country]))]))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.stderr.write("usage: python orders.py PATH_TO_CSV\n")
        sys.exit(2)
    main(sys.argv[1])
