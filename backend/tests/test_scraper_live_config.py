"""PIPE-05: committed live scraper config/spider review checks."""

from __future__ import annotations

import threading

from app.scrapers import scraper as scraper_mod
from app.scrapers.config import get_site_cfg


def test_runinga_and_jobwebkenya_live_config():
    runinga = get_site_cfg("runinga")
    assert runinga["base_url"] == "https://runinga.com"
    assert runinga["verify_tls"] is True
    assert runinga["content_separator"] == "\n"
    assert "jobs-in-kenya" in runinga["listing_path"]

    jobwebkenya = get_site_cfg("jobwebkenya")
    selector = jobwebkenya["listing_selector"]
    assert "li.job a[href^='/jobs/']" in selector
    assert "https://jobwebkenya.com/jobs/" in selector
    assert ", " in selector


def test_spider_passes_verify_tls_and_uses_content_separator(monkeypatch):
    seen = {}

    class _Response:
        status_code = 200

    def fake_get(session, url, **kwargs):
        seen["url"] = url
        seen["kwargs"] = kwargs
        return _Response()

    monkeypatch.setattr(scraper_mod, "rate_limited_get", fake_get)

    spider = scraper_mod.SiteSpider.__new__(scraper_mod.SiteSpider)
    spider.session = object()
    spider.verify_tls = True
    spider.content_sel = "div.content"
    spider.content_separator = "\n"
    spider.status = "success"
    spider.error = None
    spider._stats_lock = threading.Lock()
    spider.stats = {"http_errors": [], "http_status": None}

    resp = spider.fetch("https://runinga.com/job/1")
    assert resp is not None
    assert seen["kwargs"] == {"verify": True}

    html = '<div class="content"><p>First line</p><p>Second line</p></div>'
    assert spider.parse_content(html) == "First line\nSecond line"

    spider.verify_tls = False
    spider.content_separator = ""
    spider.fetch("https://www.jobwebkenya.com/jobs/1")
    assert seen["kwargs"] == {"verify": False}
    assert spider.parse_content(html) == "First lineSecond line"
