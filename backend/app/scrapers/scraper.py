# ruff: noqa: E402
import warnings

from urllib3.exceptions import NotOpenSSLWarning

warnings.filterwarnings("ignore", category=NotOpenSSLWarning, module="urllib3")

import argparse
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import urljoin

import urllib3
from bs4 import BeautifulSoup

from .config import SITES, USE_POSTGRES, get_site_cfg
from .db import Database
from .postgres_db import PostgresJobDatabase
from .utils import extract_application_url, get_session, rate_limited_get

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def setup_logging(log_file: str = "scraper.log"):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-8s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_file, mode="a"),
        ],
    )


@dataclass
class JobListing:
    title: str
    full_link: str
    content: str = ""


class SiteSpider:
    def __init__(
        self,
        site_name: str,
        *,
        use_postgres: bool | None = None,
        max_pages: int | None = None,
    ):
        cfg = get_site_cfg(site_name)
        self.base_url = cfg["base_url"]
        self.list_path = cfg["listing_path"]
        self.list_sel = cfg["listing_selector"]
        self.title_attr = cfg["title_attribute"]
        self.content_sel = cfg["content_selector"]

        if use_postgres is None:
            use_postgres = USE_POSTGRES
        self.use_postgres = bool(use_postgres)
        self.max_pages = max_pages

        self.session = get_session()
        if self.use_postgres:
            self.db = PostgresJobDatabase()
        else:
            self.db = Database()

    def fetch(self, url: str):
        try:
            resp = rate_limited_get(self.session, url, verify=False)
            return resp
        except Exception as e:
            logging.error(f"Fetch error {url}: {e}")
            return None

    def parse_listings(self, html: str):
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.select(self.list_sel):
            title = (a.get(self.title_attr) or a.get_text()).strip()
            href = a.get("href", "")
            if href:
                yield title, urljoin(self.base_url, href)

    def parse_content(self, html: str):
        soup = BeautifulSoup(html, "html.parser")
        node = soup.select_one(self.content_sel)
        return node.get_text(strip=True) if node else ""

    def parse_application_url(self, html: str, page_url: str):
        """Find a real application destination on the detail page, if any."""
        return extract_application_url(
            html, page_url, content_selector=self.content_sel
        )

    def run(self) -> int:
        self.db.connect()
        logging.info("Starting scraper run until non-200 or empty page...")

        # Keep memory stable even if a source returns an unexpectedly large page.
        max_workers = int(os.getenv("SCRAPER_WORKERS", "5"))
        insert_batch_size = max(int(os.getenv("SCRAPER_INSERT_BATCH_SIZE", "50")), 1)
        content_max_chars = max(int(os.getenv("SCRAPER_CONTENT_MAX_CHARS", "50000")), 0)

        page = 1
        seen_links: set[str] = set()
        inserted_total = 0

        def worker(item):
            title, link = item
            resp = self.fetch(link)
            content = ""
            application_url = None
            if resp and resp.status_code == 200:
                content = self.parse_content(resp.text)
                application_url = self.parse_application_url(resp.text, link)
            if content_max_chars and len(content) > content_max_chars:
                content = content[:content_max_chars]
            return (title, link, content, application_url)

        executor = ThreadPoolExecutor(max_workers=max_workers)
        try:
            while True:
                if self.max_pages is not None and page > self.max_pages:
                    logging.info("Reached max_pages=%s, stopping.", self.max_pages)
                    break

                url = self.base_url + self.list_path.format(page=page)
                resp = self.fetch(url)
                if not resp or resp.status_code != 200:
                    logging.info(
                        "Stopping at page %s (HTTP %s)",
                        page,
                        resp.status_code if resp else "error",
                    )
                    break

                html = resp.text
                listings = []
                for title, link in self.parse_listings(html):
                    if not link:
                        continue
                    if link in seen_links:
                        continue
                    seen_links.add(link)
                    listings.append((title, link))

                if not listings:
                    logging.info("No listings found on page %s, stopping.", page)
                    break

                logging.info("Page %s: found %s listings", page, len(listings))

                batch = []
                for row in executor.map(worker, listings):
                    batch.append(row)
                    if len(batch) >= insert_batch_size:
                        inserted_total += self.db.batch_insert(batch)
                        batch.clear()
                if batch:
                    inserted_total += self.db.batch_insert(batch)

                page += 1
        finally:
            executor.shutdown(wait=True)

        logging.info(
            "Total pages scraped: %s, unique listings: %s",
            page - 1,
            len(seen_links),
        )
        self.db.close()
        logging.info(f"Inserted {inserted_total} jobs into database. Scraper done.")
        return int(inserted_total)


def main():
    parser = argparse.ArgumentParser(
        description="Generic job scraper (choices: " + ", ".join(SITES.keys()) + ")"
    )
    parser.add_argument(
        "--site",
        required=True,
        choices=SITES.keys(),
        help="Which site to scrape (key in config.yaml)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Stop after scraping this many listing pages (default: no limit)",
    )
    db_mode = parser.add_mutually_exclusive_group()
    db_mode.add_argument(
        "--postgres",
        action="store_true",
        help="Force PostgreSQL writes (ignores USE_POSTGRES env)",
    )
    db_mode.add_argument(
        "--sqlite",
        action="store_true",
        help="Force SQLite writes (ignores USE_POSTGRES env)",
    )
    args = parser.parse_args()

    setup_logging()
    logging.info(f"Running scraper for site: {args.site}")
    use_postgres = None
    if args.postgres:
        use_postgres = True
    elif args.sqlite:
        use_postgres = False

    spider = SiteSpider(args.site, use_postgres=use_postgres, max_pages=args.max_pages)
    inserted = spider.run()
    logging.info("Inserted %s new jobs.", inserted)


if __name__ == "__main__":
    main()
