# scrapers/main.py
import argparse
import logging
import time

from .scraper import SiteSpider
from .config import SITES

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)


def scrape_site(
    site_name: str,
    *,
    use_postgres: bool | None = None,
    max_pages: int | None = None,
) -> dict:
    """Scrape a specific site and return per-site status and telemetry.

    Status is ``success`` (all pages/details fetched), ``degraded`` (some
    listings/pages/details failed, with any HTTP status recorded), or ``error``
    (the site could not be scraped at all).
    """
    started = time.perf_counter()
    if site_name not in SITES:
        logging.error(
            f"Unknown site: {site_name}. Available sites: {list(SITES.keys())}"
        )
        return {
            "site": site_name,
            "status": "error",
            "error": "unknown_site",
            "inserted": 0,
            "pages": 0,
            "duration_seconds": round(time.perf_counter() - started, 3),
            "http_status": None,
            "stats": {},
        }

    spider = None
    try:
        logging.info(f"Starting scrape for {site_name}")
        spider = SiteSpider(site_name, use_postgres=use_postgres, max_pages=max_pages)
        inserted = int(spider.run() or 0)
        raw_stats: dict = {}
        stats_getter = getattr(spider, "get_stats", None)
        if callable(stats_getter):
            raw_stats = dict(stats_getter() or {})
        elif isinstance(getattr(spider, "stats", None), dict):
            raw_stats = dict(spider.stats)
        stats_status = raw_stats.get("status") or getattr(spider, "status", "success")
        status = (
            stats_status
            if stats_status in {"success", "degraded", "error"}
            else "success"
        )
        error = raw_stats.get("error") or getattr(spider, "error", None)
        result = {
            "site": site_name,
            "status": status,
            "inserted": inserted,
            "pages": int(raw_stats.get("pages") or 0),
            "duration_seconds": round(time.perf_counter() - started, 3),
            "http_status": raw_stats.get("http_status"),
            "error": error,
            "stats": raw_stats,
        }
        if status == "success":
            logging.info(f"Successfully completed scraping {site_name}")
        elif status == "degraded":
            logging.warning("Partially scraped %s: %s", site_name, error)
        else:
            logging.error("Failed to scrape %s: %s", site_name, error)
        return result
    except Exception as e:
        logging.error(f"Failed to scrape {site_name}: {e}")
        raw_stats = {}
        if spider is not None:
            stats_getter = getattr(spider, "get_stats", None)
            if callable(stats_getter):
                raw_stats = dict(stats_getter() or {})
            elif isinstance(getattr(spider, "stats", None), dict):
                raw_stats = dict(spider.stats)
        status = "degraded" if int(raw_stats.get("pages") or 0) > 0 else "error"
        raw_stats["status"] = status
        raw_stats["error"] = str(e)
        return {
            "site": site_name,
            "status": status,
            "error": str(e),
            "inserted": int(raw_stats.get("inserted") or 0),
            "pages": int(raw_stats.get("pages") or 0),
            "duration_seconds": round(time.perf_counter() - started, 3),
            "http_status": raw_stats.get("http_status"),
            "stats": raw_stats,
        }


def scrape_all_sites(*, use_postgres: bool | None = None, max_pages: int | None = None):
    """Scrape all configured sites and aggregate per-site status."""
    started = time.perf_counter()
    results: dict[str, dict] = {}
    for site_name in SITES.keys():
        logging.info(f"\n{'=' * 50}")
        logging.info(f"SCRAPING: {site_name.upper()}")
        logging.info(f"{'=' * 50}")

        results[site_name] = scrape_site(
            site_name, use_postgres=use_postgres, max_pages=max_pages
        )

    # Summary
    logging.info(f"\n{'=' * 50}")
    logging.info("SCRAPING SUMMARY")
    logging.info(f"{'=' * 50}")

    successful = [
        site for site, res in results.items() if res.get("status") == "success"
    ]
    degraded = [
        site for site, res in results.items() if res.get("status") == "degraded"
    ]
    failed = [site for site, res in results.items() if res.get("status") == "error"]

    logging.info(f"Successful: {len(successful)} sites")
    for site in successful:
        logging.info(f"  ✓ {site}")

    if degraded:
        logging.info(f"Degraded: {len(degraded)} sites")
        for site in degraded:
            logging.info(f"  ! {site} ({results[site].get('error')})")

    if failed:
        logging.info(f"Failed: {len(failed)} sites")
        for site in failed:
            logging.info(f"  ✗ {site}")

    inserted_total = sum(
        int(res.get("inserted") or 0)
        for res in results.values()
        if isinstance(res, dict)
    )
    pages_total = sum(
        int(res.get("pages") or 0) for res in results.values() if isinstance(res, dict)
    )
    if not results:
        overall_status = "success"
    elif not successful and not degraded:
        overall_status = "error"
    elif failed or degraded:
        overall_status = "degraded"
    else:
        overall_status = "success"
    return {
        "status": overall_status,
        "inserted_total": inserted_total,
        "pages_total": pages_total,
        "duration_seconds": round(time.perf_counter() - started, 3),
        "successful_sites": successful,
        "degraded_sites": degraded,
        "failed_sites": failed,
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description="Job site scraper")
    parser.add_argument(
        "--site",
        choices=list(SITES.keys()) + ["all"],
        default="all",
        help="Site to scrape (default: all)",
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
    parser.add_argument(
        "--list-sites", action="store_true", help="List available sites"
    )

    args = parser.parse_args()

    use_postgres = None
    if args.postgres:
        use_postgres = True
    elif args.sqlite:
        use_postgres = False

    if args.list_sites:
        print("Available sites:")
        for site in SITES.keys():
            print(f"  - {site}")
        return

    if args.site == "all":
        scrape_all_sites(use_postgres=use_postgres, max_pages=args.max_pages)
    else:
        scrape_site(args.site, use_postgres=use_postgres, max_pages=args.max_pages)


if __name__ == "__main__":
    main()
