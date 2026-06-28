"""
scraper.py — Catalog Scraper

Scrapes a product catalog (name, part/SKU, price, description, rating, reviews,
and product URL) into clean structured data. Built against the public
scraping-practice catalog at webscraper.io/test-sites/e-commerce, whose page
structure mirrors a real product storefront (product cards with title,
price, description, rating).

Swap BASE_URL / the CSS selectors in CONFIG to point this at a different
catalog — the rest of the pipeline (dedupe, pagination, retry, export) stays
the same.

Author: Jared Jowett (GremlinHunter)
"""

from __future__ import annotations

import csv
import time
import logging
from dataclasses import dataclass, asdict
from typing import Iterable

import requests
from bs4 import BeautifulSoup

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("scraper")


# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
CONFIG = {
    # Catalog pages to scrape. Add more category/pagination URLs here.
    "start_urls": [
        "https://webscraper.io/test-sites/e-commerce/static/computers/laptops",
        "https://webscraper.io/test-sites/e-commerce/static/computers/tablets",
    ],
    # CSS selectors — change these to retarget a different catalog.
    "selectors": {
        "card": "div.product-wrapper",
        "title": "a.title",
        "price": "h4.price",
        "description": "p.description",
        "rating": "p[data-rating]",
        "reviews": "p.review-count",
        "link": "a.title",
    },
    "request": {
        "headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        },
        "timeout": 20,
        "delay_seconds": 1.0,   # politeness pause between requests
        "max_retries": 3,
    },
    "base_url": "https://webscraper.io",
}


# --------------------------------------------------------------------------- #
# Data model
# --------------------------------------------------------------------------- #
@dataclass
class Part:
    """One catalog item, normalized."""
    name: str
    sku: str
    price: float
    currency: str
    description: str
    rating: int
    reviews: int
    url: str

    @property
    def in_stock(self) -> bool:
        # Demo rule: items with at least one review are treated as stocked.
        # Replace with a real stock selector when a catalog exposes one.
        return self.reviews > 0


# --------------------------------------------------------------------------- #
# Core scraping
# --------------------------------------------------------------------------- #
def fetch(url: str, cfg: dict = CONFIG) -> str:
    """GET a URL with retries and a polite delay. Returns HTML text."""
    rq = cfg["request"]
    last_err: Exception | None = None
    for attempt in range(1, rq["max_retries"] + 1):
        try:
            resp = requests.get(url, headers=rq["headers"], timeout=rq["timeout"])
            resp.raise_for_status()
            time.sleep(rq["delay_seconds"])
            return resp.text
        except requests.RequestException as e:
            last_err = e
            wait = attempt * 2
            log.warning("fetch failed (%s/%s) for %s: %s — retrying in %ss",
                        attempt, rq["max_retries"], url, e, wait)
            time.sleep(wait)
    raise RuntimeError(f"Could not fetch {url} after {rq['max_retries']} tries") from last_err


def _clean_price(text: str) -> tuple[float, str]:
    """'$295.99' -> (295.99, '$'). Falls back to (0.0, '') on junk."""
    text = text.strip()
    currency = ""
    for sym in ("$", "\u00a3", "\u20ac"):
        if sym in text:
            currency = sym
            break
    digits = "".join(ch for ch in text if ch.isdigit() or ch == ".")
    try:
        return round(float(digits), 2), currency
    except ValueError:
        return 0.0, currency


def _sku_from_url(url: str) -> str:
    """Derive a stable SKU from the product URL's trailing id."""
    tail = url.rstrip("/").split("/")[-1]
    return f"P-{tail}" if tail.isdigit() else tail or "UNKNOWN"


def parse_card(card, cfg: dict = CONFIG) -> Part | None:
    """Turn one product-card element into a Part, or None if unparseable."""
    sel = cfg["selectors"]
    try:
        title_el = card.select_one(sel["title"])
        name = (title_el.get("title") or title_el.get_text()).strip()

        price_el = card.select_one(sel["price"])
        price, currency = _clean_price(price_el.get_text() if price_el else "")

        desc_el = card.select_one(sel["description"])
        description = desc_el.get_text(strip=True) if desc_el else ""

        rating_el = card.select_one(sel["rating"])
        rating = int(rating_el.get("data-rating", 0)) if rating_el else 0

        rev_el = card.select_one(sel["reviews"])
        reviews = 0
        if rev_el:
            num = "".join(ch for ch in rev_el.get_text() if ch.isdigit())
            reviews = int(num) if num else 0

        href = title_el.get("href", "")
        url = href if href.startswith("http") else cfg["base_url"] + href

        return Part(
            name=name,
            sku=_sku_from_url(url),
            price=price,
            currency=currency or "$",
            description=description,
            rating=rating,
            reviews=reviews,
            url=url,
        )
    except Exception as e:  # one bad card shouldn't kill the run
        log.warning("skipping a card: %s", e)
        return None


def scrape_page(html: str, cfg: dict = CONFIG) -> list[Part]:
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select(cfg["selectors"]["card"])
    parts = [p for p in (parse_card(c, cfg) for c in cards) if p]
    log.info("parsed %s parts from page", len(parts))
    return parts


def scrape_catalog(urls: Iterable[str] | None = None, cfg: dict = CONFIG) -> list[Part]:
    """Scrape every start URL, dedupe by SKU, return the combined catalog."""
    urls = list(urls) if urls is not None else cfg["start_urls"]
    seen: dict[str, Part] = {}
    for url in urls:
        log.info("scraping %s", url)
        try:
            html = fetch(url, cfg)
        except RuntimeError as e:
            log.error("giving up on %s: %s", url, e)
            continue
        for part in scrape_page(html, cfg):
            seen.setdefault(part.sku, part)  # first occurrence wins
    log.info("catalog complete: %s unique parts", len(seen))
    return list(seen.values())


# --------------------------------------------------------------------------- #
# Lightweight CSV export (the polished Excel export lives in picker.py)
# --------------------------------------------------------------------------- #
def to_csv(parts: list[Part], path: str = "catalog.csv") -> None:
    if not parts:
        log.warning("nothing to write")
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(asdict(parts[0]).keys()))
        writer.writeheader()
        for p in parts:
            writer.writerow(asdict(p))
    log.info("wrote %s rows to %s", len(parts), path)


if __name__ == "__main__":
    catalog = scrape_catalog()
    to_csv(catalog)
    print(f"\nScraped {len(catalog)} parts. Sample:")
    for p in catalog[:3]:
        stock = "IN STOCK" if p.in_stock else "out"
        print(f"  {p.sku:10} {p.name[:40]:40} {p.currency}{p.price:<8} [{stock}]")
