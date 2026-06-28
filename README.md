# Catalog Scraper & Spreadsheet Builder

A Python tool that scrapes a product catalog, matches it against a parts/product list, and produces a formatted Excel workbook — pricing and organizing the data automatically.

Provide a list of items and quantities; receive an organized spreadsheet with unit prices, line totals, stock status, product links, and a grand total.

> Built by **Jared Jowett** — Python automation, web scraping & debugging.

---

## Capabilities

- **Scrapes** product data (name, SKU, price, description, availability) with retry logic and rate-limiting for reliable, uninterrupted collection
- **Matches** a customer pick list to the catalog by SKU, name, or keyword
- **Produces** an Excel workbook with three tabs: Pick List, Not Found, and Full Catalog
- **Flags** stock status, totals the order, and leaves unverifiable records blank rather than guessing

Built in Python with BeautifulSoup and openpyxl. Config-driven architecture allows retargeting to a different catalog by adjusting the URL and selectors.

Designed for buyers, retailers, and resellers who need catalog data collected and priced without manual effort.

---

## Quick start

```bash
# 1. install dependencies
pip install -r requirements.txt

# 2. live scrape + build the spreadsheet
python main.py

# 3. or rebuild from a cached catalog (no network needed)
python main.py --offline catalog.csv
```

Edit `pick_list.csv` to change what gets picked:

```csv
query,quantity
keyword,4
sku,1
```

---

## Retargeting to a different catalog

The scraper is config-driven. To point it at another storefront, edit `CONFIG` in **`scraper.py`**:

```python
CONFIG = {
    "start_urls": [ "https://your-catalog.com/category" ],
    "selectors": {
        "card":  "div.product-wrapper",
        "title": "a.title",
        "price": "h4.price",
        # ...
    },
}
```

Everything downstream — dedupe, matching, Excel export — stays the same.

> **Note on the demo target:** this scrapes [`webscraper.io/test-sites`](https://webscraper.io/test-sites), a public sandbox built specifically for scraping practice. Its product-card structure mirrors a real storefront, so the same code retargets to a live catalog by swapping the URL and selectors. Always check a site's terms before scraping it in production.

---

## Project structure

```
catalog-scraper/
├── scraper.py        # catalog scraper (requests + BeautifulSoup), retry + rate-limit
├── picker.py         # matching logic + formatted Excel export (openpyxl)
├── main.py           # end-to-end runner (live or --offline)
├── pick_list.csv     # sample request list
├── catalog.csv       # sample cached catalog (for offline runs)
├── requirements.txt
└── sample_output/    # example generated workbook
```

## Design notes

- **Resilient:** one malformed product card is logged and skipped, never crashes the run; failed requests retry with backoff.
- **Polite:** configurable delay between requests, single realistic user-agent.
- **Typed & clean:** dataclasses for the data model, logging instead of prints in the library code.
- **Reusable:** scraping, matching, and exporting are separate modules you can import independently.

## License

MIT — free to use and adapt.
