"""
main.py — Catalog Picker (end-to-end)

Scrapes the catalog, reads a customer pick list from pick_list.csv, matches it,
and builds a formatted Excel workbook.

Usage:
    python main.py                      # live scrape + build
    python main.py --offline catalog.csv  # build from a saved catalog (no network)

The --offline mode lets you rebuild the spreadsheet from previously-scraped data
without hitting the site again.

Author: Jared Jowett (GremlinHunter)
"""

from __future__ import annotations

import csv
import sys
import argparse
import logging

from scraper import scrape_catalog, to_csv, Part
from picker import PickRequest, build_pick_list, build_workbook

log = logging.getLogger("main")


def load_pick_list(path: str = "pick_list.csv") -> list[PickRequest]:
    """Read the customer request list: columns 'query','quantity'."""
    requests: list[PickRequest] = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            qty = int(row.get("quantity", 1) or 1)
            requests.append(PickRequest(query=row["query"].strip(), quantity=qty))
    log.info("loaded %s pick-list lines from %s", len(requests), path)
    return requests


def load_catalog_csv(path: str) -> list[Part]:
    """Rebuild Part objects from a saved catalog.csv (offline mode)."""
    parts: list[Part] = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            parts.append(Part(
                name=row["name"],
                sku=row["sku"],
                price=float(row["price"]),
                currency=row["currency"],
                description=row["description"],
                rating=int(row["rating"]),
                reviews=int(row["reviews"]),
                url=row["url"],
            ))
    log.info("loaded %s parts from %s", len(parts), path)
    return parts


def main(argv=None):
    ap = argparse.ArgumentParser(description="Catalog Picker & Spreadsheet Builder")
    ap.add_argument("--offline", metavar="CATALOG_CSV",
                    help="build from a saved catalog CSV instead of scraping live")
    ap.add_argument("--pick-list", default="pick_list.csv",
                    help="customer request CSV (default: pick_list.csv)")
    ap.add_argument("--out", default="pick_list.xlsx",
                    help="output Excel path (default: pick_list.xlsx)")
    args = ap.parse_args(argv)

    # 1) get the catalog
    if args.offline:
        catalog = load_catalog_csv(args.offline)
    else:
        catalog = scrape_catalog()
        to_csv(catalog, "catalog.csv")  # cache for offline reuse

    if not catalog:
        log.error("empty catalog — nothing to do")
        return 1

    # 2) read the customer's pick list
    requests = load_pick_list(args.pick_list)

    # 3) match + build
    lines, not_found = build_pick_list(requests, catalog)
    path = build_workbook(lines, not_found, catalog, args.out)

    # 4) summary
    total = sum(l.line_total for l in lines)
    print("\n" + "=" * 52)
    print(f"  Pick list built: {path}")
    print(f"  Matched : {len(lines)} lines  (${total:,.2f})")
    print(f"  Missing : {len(not_found)} lines")
    print(f"  Catalog : {len(catalog)} parts")
    print("=" * 52)
    return 0


if __name__ == "__main__":
    sys.exit(main())
