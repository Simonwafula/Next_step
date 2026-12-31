"""Preserve advert blocks without splitting inline emphasis into separate items."""

import re
from datetime import datetime
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

_BLOCKS = {
    "p",
    "div",
    "section",
    "article",
    "li",
    "br",
    "tr",
    "td",
    "th",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
}
_SKIP = {"script", "style", "noscript", "nav", "aside", "footer", "template"}


def myjobmag_expiry_evidence(html: str) -> str | None:
    """Return the publisher's explicit notice, never generic expiry language."""
    if "expired-suggestion-jobs" not in html:
        return None
    banner = BeautifulSoup(html, "html.parser").select_one("#expired-suggestion-jobs")
    if not banner:
        return None
    text = " ".join(banner.stripped_strings)
    match = re.search(r"\bthis job(?: from .{1,255}?)?\s+has expired\b", text, re.I)
    return match.group() if match else None


def block_text(node: Tag) -> str:
    parts = []

    def visit(child):
        if isinstance(child, Comment):
            return
        if isinstance(child, NavigableString):
            parts.append(re.sub(r"\s+", " ", str(child)))
            return
        if child.name in _SKIP:
            return
        if child.name in _BLOCKS:
            parts.append("\n")
        if child.name == "li":
            parts.append("• ")
        for item in child.children:
            visit(item)
        if child.name in _BLOCKS:
            parts.append("\n")

    visit(node)
    lines = (" ".join(line.split()) for line in "".join(parts).splitlines())
    return "\n".join(line for line in lines if line and line != "•")


def _visible_dates(soup: BeautifulSoup) -> list[str]:
    result = []
    for label, field in (("Posted:", "Date posted"), ("Expires:", "Closing date")):
        tags = soup.find_all("b", string=label)
        if len(tags) != 1:
            continue
        text = tags[0].parent.get_text(" ", strip=True).removeprefix(label).strip()
        try:
            day = datetime.strptime(text, "%b %d, %Y").date()
        except ValueError:
            continue
        result.append(f"{field}: {day.isoformat()}")
    return result


def vacancy_text(soup: BeautifulSoup, node: Tag) -> str:
    if node.get("id") != "printable":
        raw = block_text(node)
        classes = set(node.get("class", []))
        if "job__details" in classes:
            # The new BrighterMonday page repeats the body for mobile and desktop.
            _, marker, body = raw.partition("Job descriptions & requirements\n")
            if marker:
                return marker + body
        if {"section", "single"} <= classes:
            header, marker, body = raw.partition("\nJob Description\n")
            if marker:
                # JobWebKenya places two recruitment ads among the job metadata.
                metadata = [
                    line
                    for line in header.splitlines()
                    if line.startswith(
                        ("• Company:", "• Location:", "• State:", "• Job type:")
                    )
                ]
                return "\n".join([*metadata, "Job Description", body])
        return raw
    bodies = node.select(".job-details")
    if len(bodies) != 1:
        # Never attach the first vacancy's metadata to a roundup.
        return block_text(node)
    lines = _visible_dates(soup)
    employers = node.select('.read-learn-more a[href^="/jobs-at/"]')
    if len(employers) == 1:
        label = employers[0].get_text(" ", strip=True)
        if label.startswith("View All Jobs at "):
            lines.append("Employer: " + label.removeprefix("View All Jobs at "))
    for row in node.select(".job-key-info li"):
        key = row.select_one(".jkey-title")
        value = row.select_one(".jkey-info")
        if key and value:
            lines.append(
                f"{key.get_text(strip=True)}: {value.get_text(' ', strip=True)}"
            )
    warning = next(
        (
            p
            for p in node.select("p")
            if p.get_text(strip=True).startswith("Never pay ")
        ),
        None,
    )
    if warning:
        lines.append("Safety notice: " + warning.get_text(" ", strip=True))
    lines.extend(["Job description", block_text(bodies[0])])
    return "\n".join(lines)


def myjobmag_application(soup: BeautifulSoup, page_url: str) -> str | None:
    """Accept only the publisher's own route for the single advertised job."""
    root = soup.select_one("li#printable")
    if not root or len(root.select(".job-details")) != 1:
        return None
    titles = root.select("h2[id^=job]")
    if len(titles) != 1 or not re.fullmatch(r"job[0-9]+", titles[0]["id"]):
        return None
    canonical = soup.select_one('link[rel="canonical"][href]')
    if canonical and canonical["href"].rstrip("/") != page_url.split("?")[0].rstrip(
        "/"
    ):
        return None
    path = "/apply-now/" + titles[0]["id"][3:]
    for header in root.select("h2, h3"):
        if header.get_text(" ", strip=True).lower().rstrip(":") not in {
            "method of application",
            "how to apply",
        }:
            continue
        section = header.find_next_sibling()
        if section and section.name in {"div", "p"} and section.find("a", href=path):
            if urlsplit(page_url).scheme == "https":
                return urljoin(page_url, path)
    return None
