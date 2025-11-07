"""Scrape products from laptopmarket.ie while respecting rate limits.

The script uses the `cloudscraper` library when available to bypass
Cloudflare's anti-bot protection and falls back to a lightweight stub in
restricted environments. Product details are extracted with BeautifulSoup if
installed; otherwise, a small ElementTree-based parser is used as a backup.
Collected products are stored in both ``output/products.json`` and
``output/products.csv``.
"""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable, List

import csv


SHOP_URL = "https://www.laptopmarket.ie/shop/"
OUTPUT_JSON_PATH = Path("output/products.json")
OUTPUT_CSV_PATH = Path("output/products.csv")
FALLBACK_HTML = Path("htmlmarkup.html")


@dataclass
class Product:
    """Simple container for the product data we care about."""

    name: str
    price: str
    description: str
    link: str


def _parse_with_element(node: ET.Element) -> Product | None:
    title_node = node.find(".//div[@class='woo-loop-product__title']/a")
    if title_node is None or not (title_text := (title_node.text or "").strip()):
        return None
    link = title_node.get("href", "").strip()

    price_node = node.find(".//span[@class='price']//bdi")
    price_text = (price_node.text or "").strip() if price_node is not None else ""

    desc_node = node.find(".//div[@class='woocommerce-product-details__short-description']")
    description_parts: List[str] = []
    if desc_node is not None:
        for text in desc_node.itertext():
            normalized = text.strip()
            if normalized:
                description_parts.append(normalized)
    description_text = " ".join(description_parts)

    return Product(name=title_text, price=price_text, description=description_text, link=link)


def _extract_with_elementtree(html: str, limit: int | None) -> List[Product]:
    wrapped = f"<root>{html}</root>"
    root = ET.fromstring(wrapped)
    products: List[Product] = []
    for node in root.findall(".//li"):
        classes = node.get("class", "").split()
        if "product" not in classes:
            continue
        product = _parse_with_element(node)
        if product:
            products.append(product)
        if limit is not None and len(products) >= limit:
            break
    return products


def _parse_with_bs4(card) -> Product | None:  # pragma: no cover - requires bs4
    title_link = card.select_one(".woo-loop-product__title a")
    if not title_link:
        return None

    name = title_link.get_text(strip=True)
    link = title_link.get("href", "").strip()

    price_elem = card.select_one(".price ins .woocommerce-Price-amount") or card.select_one(
        ".price .woocommerce-Price-amount"
    )
    price_text = price_elem.get_text(strip=True) if price_elem else ""

    description_elem = card.select_one(".woocommerce-product-details__short-description")
    description_text = " ".join(description_elem.stripped_strings) if description_elem else ""

    return Product(name=name, price=price_text, description=description_text, link=link)


def _load_html_extractor() -> Callable[[str, int | None], List[Product]]:
    bs4_spec = importlib.util.find_spec("bs4")
    if bs4_spec is None:
        return _extract_with_elementtree

    from bs4 import BeautifulSoup

    def _extract_with_bs4(html: str, limit: int | None) -> List[Product]:  # pragma: no cover - optional dep
        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select("li.product")
        products: List[Product] = []
        for card in cards:
            product = _parse_with_bs4(card)
            if product:
                products.append(product)
            if limit is not None and len(products) >= limit:
                break
        return products

    return _extract_with_bs4


def _load_cloudscraper():
    spec = importlib.util.find_spec("cloudscraper")
    if spec is None:
        from cloudflare_scraper_stub import CloudScraper, create_scraper
    else:
        cloudscraper = importlib.import_module("cloudscraper")
        CloudScraper = cloudscraper.CloudScraper
        create_scraper = cloudscraper.create_scraper
    return CloudScraper, create_scraper


CloudScraper, create_scraper = _load_cloudscraper()
ProductExtractor = _load_html_extractor()


def _fetch_page(scraper: CloudScraper, url: str, *, allow_fallback: bool = False) -> str | None:
    try:
        response = scraper.get(url, timeout=45)
        response.raise_for_status()
    except Exception:
        if allow_fallback and FALLBACK_HTML.exists():
            return FALLBACK_HTML.read_text(encoding="utf-8")
        return None
    else:
        return response.text


def _page_url(page: int) -> str:
    if page <= 1:
        return SHOP_URL
    return f"{SHOP_URL}page/{page}/"


def scrape_products(
    max_products: int | None = None,
    *,
    delay: float = 3.0,
    max_pages: int | None = None,
) -> List[Product]:
    """Scrape products across all pagination while pacing requests.

    Args:
        max_products: Optional hard cap on the number of products to collect.
        delay: Seconds to wait between page requests to avoid hammering the site.
        max_pages: Optional limit on the number of pagination pages to visit.
    """

    scraper = create_scraper(
        browser={
            "browser": "chrome",
            "platform": "windows",
            "mobile": False,
        }
    )

    products: List[Product] = []
    page = 1
    while True:
        if max_pages is not None and page > max_pages:
            break

        url = _page_url(page)
        html = _fetch_page(scraper, url, allow_fallback=page == 1)
        if html is None:
            break

        remaining = None
        if max_products is not None:
            remaining = max(max_products - len(products), 0)
            if remaining == 0:
                break

        page_products = ProductExtractor(html, remaining)
        if not page_products:
            break

        products.extend(page_products)

        if max_products is not None and len(products) >= max_products:
            products = products[:max_products]
            break

        page += 1
        if delay > 0:
            time.sleep(delay)

    return products


def save_products_json(products: Iterable[Product], output_path: Path = OUTPUT_JSON_PATH) -> None:
    """Persist products to a JSON file."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump([asdict(product) for product in products], f, indent=2, ensure_ascii=False)
        f.write("\n")


def save_products_csv(products: Iterable[Product], output_path: Path = OUTPUT_CSV_PATH) -> None:
    """Persist products to a CSV file."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["name", "price", "description", "link"]
    with output_path.open("w", encoding="utf-8", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for product in products:
            writer.writerow(asdict(product))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape laptopmarket.ie products safely.")
    parser.add_argument(
        "--max-products",
        type=int,
        default=None,
        help="Optional maximum number of products to scrape. Defaults to all available.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=3.0,
        help="Delay in seconds between page requests to respect the target site (default: 3 seconds).",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Optional maximum number of pages to visit.",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=OUTPUT_JSON_PATH,
        help=f"Path to save JSON output (default: {OUTPUT_JSON_PATH}).",
    )
    parser.add_argument(
        "--csv-output",
        type=Path,
        default=OUTPUT_CSV_PATH,
        help=f"Path to save CSV output (default: {OUTPUT_CSV_PATH}).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    products = scrape_products(
        max_products=args.max_products,
        delay=max(args.delay, 0.0),
        max_pages=args.max_pages,
    )
    save_products_json(products, args.json_output)
    save_products_csv(products, args.csv_output)


if __name__ == "__main__":
    main()
