"""Adds a note when a new AI model is released.

1. Read the news feeds below.
2. Ask the AI which new headlines announce a new model.
3. Read each of those articles and ask the AI to write a short note from it.
"""

import logging
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx2
from django.utils import timezone as django_timezone

from . import ai
from .models import NewsCheck, NewsItem, Note

logger = logging.getLogger(__name__)

# Company blogs first: they are the best source for their own models.
FEEDS = [
    "https://openai.com/news/rss.xml",
    "https://blog.google/innovation-and-ai/models-and-research/rss/",
    "https://deepmind.google/blog/rss.xml",
    "https://mistral.ai/rss.xml",
    # News sites, for companies without a feed (such as Anthropic)
    "https://9to5mac.com/guides/ai/feed/",
    "https://the-decoder.com/feed/",
]
SITES = {urlsplit(feed).hostname for feed in FEEDS}

CHECK_EVERY = timedelta(hours=3)
LOOK_BACK = timedelta(days=14)
MOST_NOTES_PER_CHECK = 5  # keeps us inside the free AI limit; the rest come next time


class NewsError(Exception):
    """No feed could be read. The message is written for the user."""


def start_check(wait=CHECK_EVERY):
    """Return True if it is time to check. Two open tabs never both get True."""
    now = django_timezone.now()
    _, created = NewsCheck.objects.get_or_create(pk=1, defaults={"checked_at": now})
    return created or bool(
        NewsCheck.objects.filter(pk=1, checked_at__lte=now - wait).update(checked_at=now)
    )


def _download(url):
    response = httpx2.get(
        url, timeout=10, follow_redirects=True, headers={"User-Agent": "SmartNotes/1.0"}
    )
    response.raise_for_status()
    return response


def _read_feed(url):
    """Return the recent headlines of one feed, or None if it cannot be read."""
    try:
        root = ET.fromstring(_download(url).content)
    except (httpx2.HTTPError, ET.ParseError) as error:
        logger.warning("Could not read %s: %s", url, error)
        return None

    oldest = datetime.now(timezone.utc) - LOOK_BACK
    headlines = []
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip()
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except ValueError:
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if published >= oldest and _is_known_site(link):
            headlines.append({
                "link": link,
                "title": (item.findtext("title") or "").strip(),
                "summary": _plain_text(item.findtext("description") or "")[:600],
                "date": published.date(),
            })
    return headlines


def _is_known_site(url):
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.hostname in SITES


class _TextReader(HTMLParser):
    """Collects the words of a page, without menus and scripts, and its preview image."""

    SKIP = {"script", "style", "nav", "header", "footer", "aside", "noscript", "svg"}

    def __init__(self):
        super().__init__()
        self.skipping = 0
        self.words = []
        self.image = ""

    def handle_starttag(self, tag, attrs):
        self.skipping += tag in self.SKIP
        if tag == "meta" and not self.image:
            attrs = dict(attrs)
            if (attrs.get("property") or attrs.get("name")) in ("og:image", "twitter:image"):
                self.image = (attrs.get("content") or "").strip()

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skipping:
            self.skipping -= 1

    def handle_data(self, data):
        if not self.skipping:
            self.words += data.split()


def _plain_text(html):
    reader = _TextReader()
    reader.feed(html)
    return " ".join(reader.words)


def _read_article(headline):
    """Return (text, image link). Without the page, the text is the feed summary."""
    try:
        page = _download(headline["link"])
        if _is_known_site(str(page.url)):
            reader = _TextReader()
            reader.feed(page.text)
            image = urljoin(str(page.url), reader.image) if reader.image else ""
            if not image.startswith("https://") or len(image) > 1000:
                image = ""
            return " ".join(reader.words)[:15000] or headline["summary"], image
    except httpx2.HTTPError as error:
        logger.warning("Could not read %s: %s", headline["link"], error)
    return headline["summary"], ""


def _mix_companies(releases):
    """Put one release per company first, so one busy company does not fill the list."""
    count = {}
    turns = []
    for release in releases:
        company = release["company"].lower()
        turns.append(count.get(company, 0))
        count[company] = turns[-1] + 1
    return [release for _, release in sorted(zip(turns, releases), key=lambda pair: pair[0])]


def add_new_releases():
    """Look for new models and return the notes that were added."""
    with ThreadPoolExecutor(len(FEEDS)) as pool:
        feeds = [feed for feed in pool.map(_read_feed, FEEDS) if feed is not None]
    if not feeds:
        raise NewsError("Could not reach the news sites. Check your internet connection and try again.")

    # Skip everything we looked at before, so a deleted note never comes back.
    seen = set(NewsItem.objects.values_list("link", flat=True))
    fresh = {h["link"]: h for feed in feeds for h in feed if h["link"] not in seen}
    headlines = list(fresh.values())
    if not headlines:
        return []

    known = NewsItem.objects.exclude(model_name="").values_list("model_name", flat=True)
    releases = _mix_companies(ai.find_releases(headlines, list(known)))
    chosen = {release["link"] for release in releases}
    NewsItem.objects.bulk_create(
        [NewsItem(link=h["link"]) for h in headlines if h["link"] not in chosen],
        ignore_conflicts=True,
    )

    notes = []
    for release in releases[:MOST_NOTES_PER_CHECK]:
        try:
            article, image = _read_article(release)
            written = ai.write_news_note(release, article)
        except ai.AIError as error:
            if not notes:
                raise
            logger.warning("Stopped early, the rest will be tried next time: %s", error)
            break
        if written is None:  # the full article was about something else
            NewsItem.objects.get_or_create(link=release["link"])
            continue
        title, body = written
        notes.append(Note.objects.create(
            title=title[:200], body=body, source_url=release["link"], image_url=image,
            published_on=release["date"],
            tags=["ai news", release["company"].lower()],
        ))
        NewsItem.objects.get_or_create(
            link=release["link"], defaults={"model_name": release["model_name"][:200]}
        )
    return notes
