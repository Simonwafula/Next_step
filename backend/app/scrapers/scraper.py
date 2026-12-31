# ruff: noqa: E402
import warnings

from urllib3.exceptions import NotOpenSSLWarning

warnings.filterwarnings("ignore", category=NotOpenSSLWarning, module="urllib3")

import argparse
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import urljoin

import urllib3
from bs4 import BeautifulSoup

from .config import SITES, USE_POSTGRES, get_site_cfg
from .db import Database
from .postgres_db import PostgresJobDatabase
from .vacancy import myjobmag_expiry_evidence, vacancy_text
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
        self.preserve_blocks = cfg.get("preserve_blocks", False)
        self.content_separator = cfg.get("content_separator", "")
        self.verify_tls = cfg.get("verify_tls", False)

        if use_postgres is None:
            use_postgres = USE_POSTGRES
        self.use_postgres = bool(use_postgres)
        self.max_pages = max_pages

        self.session = get_session()
        self._stats_lock = threading.Lock()
        self.status = "success"
        self.error: str | None = None
        self.stats: dict = {}
        self._reset_stats()
        if self.use_postgres:
            self.db = PostgresJobDatabase()
        else:
            self.db = Database()

    def _reset_stats(self) -> None:
        with self._stats_lock:
            self.stats = {
                "status": "success",
                "pages": 0,
                "page_requests": 0,
                "listings_seen": 0,
                "detail_requests": 0,
                "detail_failures": 0,
                "expired_observed": 0,
                "listings_inserted": 0,
                "http_status": None,
                "http_errors": [],
            }

    def _record_http(
        self,
        status_code,
        url: str,
        *,
        error: str | None = None,
    ) -> None:
        code = None
        if status_code is not None:
            try:
                code = int(status_code)
            except (TypeError, ValueError):
                code = None
        with self._stats_lock:
            if code is not None:
                self.stats["http_status"] = code
            failed = bool(error) or (code is not None and code >= 400)
            if failed:
                self.stats["http_errors"].append(
                    {
                        "url": url,
                        "status": code,
                        "error": error or f"HTTP {code}",
                    }
                )
                if len(self.stats["http_errors"]) > 20:
                    del self.stats["http_errors"][:-20]

    def _record_detail_result(
        self,
        status_code,
        url: str,
        *,
        error: str | None = None,
    ) -> None:
        code = None
        if status_code is not None:
            try:
                code = int(status_code)
            except (TypeError, ValueError):
                code = None
        failed = bool(error) or code is None or (code is not None and code >= 400)
        with self._stats_lock:
            self.stats["detail_requests"] += 1
            if code is not None:
                self.stats["http_status"] = code
        if failed:
            with self._stats_lock:
                self.stats["detail_failures"] += 1
            self._record_http(
                code,
                url,
                error=error or (f"HTTP {code}" if code is not None else "fetch failed"),
            )

    def _mark_degraded(self, reason: str) -> None:
        if self.status == "success":
            self.status = "degraded"
            self.error = reason
        with self._stats_lock:
            self.stats["status"] = self.status

    def _mark_error(self, reason: str) -> None:
        self.status = "error"
        self.error = reason
        with self._stats_lock:
            self.stats["status"] = self.status

    def get_stats(self) -> dict:
        with self._stats_lock:
            snapshot = dict(self.stats)
            snapshot["http_errors"] = list(self.stats.get("http_errors") or [])
        snapshot["status"] = self.status
        snapshot["error"] = self.error
        snapshot["inserted"] = int(snapshot.get("listings_inserted") or 0)
        return snapshot

    def fetch(self, url: str):
        try:
            resp = rate_limited_get(self.session, url, verify=self.verify_tls)
            self._record_http(getattr(resp, "status_code", None), url)
            return resp
        except Exception as e:
            response = getattr(e, "response", None)
            status_code = getattr(response, "status_code", None)
            self._record_http(status_code, url, error=str(e))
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
        if node and getattr(self, "preserve_blocks", False):
            return vacancy_text(soup, node)
        return (
            node.get_text(separator=self.content_separator, strip=True) if node else ""
        )

    def parse_application_url(self, html: str, page_url: str):
        """Find a real application destination on the detail page, if any."""
        return extract_application_url(
            html, page_url, content_selector=self.content_sel
        )

    def run(self) -> int:
        self._reset_stats()
        self.status = "success"
        self.error = None
        try:
            self.db.connect()
        except Exception as exc:
            self._mark_error(f"database connect failed: {exc}")
            raise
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
            status_code = getattr(resp, "status_code", None) if resp else None
            ok = bool(resp) and status_code == 200
            error = (
                None
                if ok
                else (
                    f"HTTP {status_code}" if status_code is not None else "fetch failed"
                )
            )
            self._record_detail_result(status_code, link, error=error)
            evidence = (
                myjobmag_expiry_evidence(resp.text)
                if ok and self.base_url == "https://www.myjobmag.co.ke"
                else None
            )
            if evidence:
                with self._stats_lock:
                    self.stats["expired_observed"] += 1
            content = self.parse_content(resp.text) if ok else ""
            application_url = (
                self.parse_application_url(resp.text, link) if ok else None
            )
            if content_max_chars and len(content) > content_max_chars:
                content = content[:content_max_chars]
            row = (title, link, content, application_url)
            return (*row, evidence) if evidence else row

        executor = ThreadPoolExecutor(max_workers=max_workers)
        try:
            while True:
                if self.max_pages is not None and page > self.max_pages:
                    logging.info("Reached max_pages=%s, stopping.", self.max_pages)
                    break

                url = self.base_url + self.list_path.format(page=page)
                with self._stats_lock:
                    self.stats["page_requests"] += 1
                resp = self.fetch(url)
                status_code = getattr(resp, "status_code", None) if resp else None
                if not resp or status_code != 200:
                    reason = (
                        f"listing page {page} failed (HTTP {status_code})"
                        if status_code is not None
                        else f"listing page {page} fetch failed"
                    )
                    self._record_http(status_code, url, error=reason)
                    logging.warning("Stopping at page %s: %s", page, reason)
                    if page == 1:
                        self._mark_error(reason)
                    else:
                        self._mark_degraded(reason)
                    break

                with self._stats_lock:
                    self.stats["pages"] += 1

                html = resp.text
                listings = []
                for title, link in self.parse_listings(html):
                    if not link:
                        continue
                    if link in seen_links:
                        continue
                    seen_links.add(link)
                    listings.append((title, link))

                with self._stats_lock:
                    self.stats["listings_seen"] += len(listings)

                if not listings:
                    logging.info("No listings found on page %s, stopping.", page)
                    break

                logging.info("Page %s: found %s listings", page, len(listings))

                batch = []
                for row in executor.map(worker, listings):
                    batch.append(row)
                    if len(batch) >= insert_batch_size:
                        inserted = int(self.db.batch_insert(batch) or 0)
                        inserted_total += inserted
                        with self._stats_lock:
                            self.stats["listings_inserted"] += inserted
                            self.stats["listings_inserted"] = max(
                                self.stats["listings_inserted"], inserted_total
                            )
                        batch.clear()
                if batch:
                    inserted = int(self.db.batch_insert(batch) or 0)
                    inserted_total += inserted
                    with self._stats_lock:
                        self.stats["listings_inserted"] += inserted
                        self.stats["listings_inserted"] = max(
                            self.stats["listings_inserted"], inserted_total
                        )

                page += 1
        except Exception as exc:
            if page == 1 and not self.stats.get("pages"):
                self._mark_error(f"scrape failed: {exc}")
            else:
                self._mark_degraded(f"scrape failed after page {page - 1}: {exc}")
            raise
        finally:
            executor.shutdown(wait=True)
            try:
                self.db.close()
            except Exception:
                logging.exception("Failed to close scraper database connection")

        detail_failures = int(self.stats.get("detail_failures") or 0)
        if detail_failures and self.status == "success":
            last_status = self.stats.get("http_status")
            suffix = f" (last HTTP {last_status})" if last_status else ""
            self._mark_degraded(
                f"{detail_failures} detail page fetch(es) failed{suffix}"
            )

        logging.info(
            "Total pages scraped: %s, unique listings: %s",
            self.stats.get("pages", 0),
            len(seen_links),
        )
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
