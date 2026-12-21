"""
Where a Short's facts come from: what the internet says about a topic, from free sources that need no key. Claude
reads them before writing (workflows/weekly_shorts.md), and tools/make/facts.py opens them again to check every quote.

  wiki_search(query)            Wikipedia article titles for a search
  wiki_page(title)              an article's plain text by section, its URL and its lead image
  wiki_excerpt(page, words)     the lead plus the sections that matter most for these words
  current_events(days)          Wikipedia's Current events portal: each item with its news links
  on_this_day(day)              Wikipedia's "On this day" events for a date (history ideas)
  news(terms, days)             recent English news articles (news sites' RSS feeds, GDELT) with their text
  article(url)                  one web page's main text (trafilatura)
  data_series(key, countries)   yearly numbers from the IMF (with its forecasts) or the World Bank
  pubmed(terms)                 PubMed's abstracts of research papers (reviews first), for the human body
  nasa_facts(body)              NASA's fact sheet of the Sun, the Moon or a planet: its numbers, as text

Answers are cached in .tmp/research/cache (a day for news, a week for the rest), so re-runs don't
ask the same thing twice. Wikimedia asks API clients for a descriptive User-Agent. GDELT allows one
request every few seconds and often answers 429 anyway (2026-10-25), so the news sites' own RSS
feeds come first and GDELT is a best-effort extra.

A news link can point anywhere (GDELT and the feeds list whatever was published, and anyone can edit
Wikipedia's Current events portal), so article() reads only ordinary public sites (2026-10-28): each
connection is checked once it's made, before anything is sent, and one to this computer, a home or
office network or a cloud's own addresses (169.254.169.254) is dropped, even when a public name or a
redirect leads there; at most MAX_PAGE bytes are read, for at most PAGE_SECONDS. A feed that declares
XML entities (which can make a small file expand without end) is skipped.

Usage:
    python tools/make/research_fetch.py wiki "Nokia"
    python tools/make/research_fetch.py search "Nokia decline smartphones"
    python tools/make/research_fetch.py events [--days 3]
    python tools/make/research_fetch.py onthisday [--date 2026-10-25]
    python tools/make/research_fetch.py news "tariffs" [--days 14]
    python tools/make/research_fetch.py data gdp_growth IND USA
    python tools/make/research_fetch.py pubmed "sleep deprivation"
    python tools/make/research_fetch.py nasa earth
"""

import argparse
import hashlib
import html
import ipaddress
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote, urlparse
from xml.etree import ElementTree

import requests
from requests.adapters import HTTPAdapter
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
from urllib3.exceptions import NewConnectionError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

from common import ASSETS_DIR, tmp_path  # noqa: E402

USER_AGENT = "research-reader/1.0 (reads public articles and statistics to cite them)"
# The IMF's firewall refuses that one (and browser-like ones) but lets known clients through, while
# Wikimedia refuses bare library agents: so each gets its own.
IMF_AGENT = f"python-requests/{requests.__version__} research-reader/1.0"
PAGE_AGENT = "Mozilla/5.0 (compatible; research-reader/1.0; reading articles to cite them)"
WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKI_REST = "https://en.wikipedia.org/api/rest_v1"
GDELT_API = "https://api.gdeltproject.org/api/v2/doc/doc"
IMF_API = "https://www.imf.org/external/datamapper/api/v1"
WORLDBANK_API = "https://api.worldbank.org/v2"
PUBMED_API = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
NASA_FACTS = "https://nssdc.gsfc.nasa.gov/planetary/factsheet"  # NASA's fact sheets (public domain), one page per body
NASA_BODIES = ("sun", "mercury", "venus", "earth", "moon", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto")
MAX_XML = 5 * 1024 * 1024  # bytes of a PubMed answer (four abstracts are ~80 KB)
TIMEOUT = 20
GDELT_SPACING = 6.0  # seconds between GDELT requests
DAY, WEEK = timedelta(days=1), timedelta(days=7)

SKIP_SECTIONS = {"see also", "references", "external links", "further reading", "notes", "bibliography",
                 "sources", "gallery", "citations", "footnotes", "explanatory notes", "works cited"}
SKIP_DOMAINS = ("youtube.com", "facebook.com", "twitter.com", "x.com", "instagram.com", "tiktok.com", "reddit.com",
                "pinterest.", "linkedin.com", "wikipedia.org")
MIN_ARTICLE = 800
MAX_PAGE = 5 * 1024 * 1024  # bytes of an article's page (they're 50 KB-2 MB)
PAGE_SECONDS = 45  # to read one page, all of it
FEEDS = [  # news sites' public RSS feeds, searched for the topic's words
    "https://feeds.bbci.co.uk/news/business/rss.xml", "https://feeds.bbci.co.uk/news/world/rss.xml",
    "https://feeds.bbci.co.uk/news/technology/rss.xml", "https://www.theguardian.com/uk/business/rss",
    "https://www.theguardian.com/world/rss", "https://www.aljazeera.com/xml/rss/all.xml",
    "https://feeds.npr.org/1001/rss.xml", "https://feeds.npr.org/1006/rss.xml",
    "https://www.cnbc.com/id/100003114/device/rss/rss.html", "https://www.cnbc.com/id/20910258/device/rss/rss.html",
    "https://www.france24.com/en/rss", "https://economictimes.indiatimes.com/rssfeedstopstories.cms",
    "https://www.livemint.com/rss/news",
]
STOPWORDS = {"the", "and", "for", "with", "from", "that", "this", "what", "when", "why", "how", "does", "will", "into",
             "after", "over", "about", "its", "his", "her", "their", "are", "was", "were", "has", "have", "who"}

# The data the Editor can ask for: key -> (source, code, what it is, unit)
DATA = {
    "gdp_growth": ("imf", "NGDP_RPCH", "Real GDP growth", "%"),
    "gdp": ("imf", "NGDPD", "GDP", "$ billion"),
    "gdp_per_person": ("imf", "NGDPDPC", "GDP per person", "$"),
    "inflation": ("imf", "PCPIPCH", "Inflation", "%"),
    "unemployment": ("imf", "LUR", "Unemployment", "%"),
    "government_debt": ("imf", "GGXWDG_NGDP", "Government debt", "% of GDP"),
    "share_of_world_economy": ("imf", "PPPSH", "Share of the world economy", "%"),
    "tariff_rate": ("worldbank", "TM.TAX.MRCH.WM.AR.ZS", "Average tariff on imports", "%"),
    "exports": ("worldbank", "NE.EXP.GNFS.ZS", "Exports", "% of GDP"),
    "imports": ("worldbank", "NE.IMP.GNFS.ZS", "Imports", "% of GDP"),
    "population": ("worldbank", "SP.POP.TOTL", "Population", "people"),
}
SOURCE_NAMES = {"imf": "IMF World Economic Outlook", "worldbank": "World Bank, World Development Indicators"}

_session = None
_pages_session = None
_gdelt_lock = threading.Lock()
_gdelt_last = 0.0


def _http() -> requests.Session:
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers["User-Agent"] = USER_AGENT
    return _session


def is_public(address: str) -> bool:
    """Whether an IP address is on the public internet: not this computer, a home or office network, or a
    cloud's own addresses."""
    ip = ipaddress.ip_address(address.split("%")[0])
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


class _PublicOnly:
    """A connection dropped as soon as it's made (before anything is sent) unless it reached a public address."""

    def _new_conn(self):
        sock = super()._new_conn()
        if not is_public(sock.getpeername()[0]):
            sock.close()
            raise NewConnectionError(self, f"{self.host} isn't a public site")
        return sock


class _PublicHTTP(_PublicOnly, HTTPConnection):
    pass


class _PublicHTTPS(_PublicOnly, HTTPSConnection):
    pass


class _PublicHTTPPool(HTTPConnectionPool):
    ConnectionCls = _PublicHTTP


class _PublicHTTPSPool(HTTPSConnectionPool):
    ConnectionCls = _PublicHTTPS


class _PublicAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = {"http": _PublicHTTPPool, "https": _PublicHTTPSPool}


def _pages() -> requests.Session:
    """The session for pages from anywhere (article): public sites only, redirects included."""
    global _pages_session
    if _pages_session is None:
        session = requests.Session()
        session.trust_env = False  # (no proxy: the address checked must be the site's own)
        session.max_redirects = 5
        session.headers["User-Agent"] = PAGE_AGENT
        session.mount("http://", _PublicAdapter())
        session.mount("https://", _PublicAdapter())
        _pages_session = session
    return _pages_session


def _body(resp: requests.Response, limit: int, seconds: float) -> bytes | None:
    """A streamed answer's bytes; None if there are more than `limit` or they take longer than `seconds`."""
    body, until = bytearray(), time.monotonic() + seconds
    for chunk in resp.iter_content(1 << 16):
        body += chunk
        if len(body) > limit or time.monotonic() > until:
            return None
    return bytes(body)


def _cached(key: str, max_age: timedelta, fetch):
    """fetch()'s answer, reused for max_age. Failures aren't cached."""
    path = tmp_path("research", "cache", hashlib.sha1(key.encode("utf-8")).hexdigest() + ".json")
    if path.exists():
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            if datetime.now(timezone.utc) - datetime.fromisoformat(saved["at"]) < max_age:
                return saved["value"]
        except (ValueError, KeyError):
            pass
    value = fetch()
    path.write_text(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "value": value}), encoding="utf-8")
    return value


WIKIMEDIA = ("wikipedia.org", "wikimedia.org")
WIKI_GAP, LONGEST_WAIT = 1.0, 60.0  # seconds: between two requests to Wikimedia; the longest "retry after" we wait out
_wiki_lock, _wiki_last = threading.Lock(), 0.0


def _pace(url: str) -> None:
    """One request at a time to Wikimedia, WIKI_GAP apart (2026-12-19: three packs at once were refused, 429)."""
    global _wiki_last
    if (urlparse(url).hostname or "").endswith(WIKIMEDIA):
        with _wiki_lock:
            time.sleep(max(0.0, _wiki_last + WIKI_GAP - time.monotonic()))
            _wiki_last = time.monotonic()


def _get_json(url: str, params: dict | None = None) -> dict | list:
    headers = {"User-Agent": IMF_AGENT} if url.startswith(IMF_API) else None
    for attempt in range(3):
        _pace(url)
        try:
            resp = _http().get(url, params=params, headers=headers, timeout=TIMEOUT)
        except requests.ConnectionError:  # a dropped connection (Wikimedia, 2026-10-26): try again shortly
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))
            continue
        if resp.status_code != 429 or attempt == 2:
            break
        wait = resp.headers.get("Retry-After", "")  # rate-limited: wait as long as it asks, then try again
        wait = float(wait) + 1 if wait.isdigit() else 5.0 * (attempt + 1)
        if wait > LONGEST_WAIT:
            break
        time.sleep(wait)
    resp.raise_for_status()
    return resp.json()


def strip_markup(text: str) -> str:
    """Plain text from a bit of HTML."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text or "")).split())


# --- Wikipedia --------------------------------------------------------------

def wiki_search(query: str, limit: int = 5) -> list[dict]:
    def fetch():
        data = _get_json(WIKI_API, {"action": "query", "list": "search", "srsearch": query, "srlimit": limit,
                                    "srprop": "snippet", "format": "json", "formatversion": 2})
        return [{"title": r["title"], "snippet": strip_markup(r.get("snippet", ""))}
                for r in data.get("query", {}).get("search", [])]
    return _cached(f"wiki_search:{query}:{limit}", WEEK, fetch)


def wiki_url(title: str) -> str:
    return "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"))


def wiki_page(title: str) -> dict | None:
    """The article's sections as [(heading, text)], with its final title (after redirects), URL and lead
    image file; None if there's no such article."""
    def fetch():
        data = _get_json(WIKI_API, {"action": "query", "prop": "extracts|pageimages", "explaintext": 1,
                                    "exsectionformat": "wiki", "piprop": "name", "redirects": 1, "titles": title,
                                    "format": "json", "formatversion": 2})
        pages = data.get("query", {}).get("pages", [])
        if not pages or pages[0].get("missing") or not pages[0].get("extract"):
            return None
        page = pages[0]
        sections, heading, buf = [], "", []
        for line in page["extract"].splitlines():
            m = re.match(r"^(=+)\s*(.+?)\s*\1\s*$", line)
            if m:
                sections.append((heading, "\n".join(buf).strip()))
                heading, buf = m.group(2), []
            elif line.strip():
                buf.append(line.strip())
        sections.append((heading, "\n".join(buf).strip()))
        return {"title": page["title"], "url": wiki_url(page["title"]), "image": page.get("pageimage"),
                "sections": [s for s in sections if s[1]]}
    return _cached(f"wiki_page:{title}", WEEK, fetch)


def place(name: str) -> tuple[float, float] | None:
    """Where a place is (latitude, longitude): its article's coordinates ("London, England", "English Channel"), or those of
    the best match for its name; None if it isn't a place on Earth."""
    def fetch():
        def at(title):
            data = _get_json(WIKI_API, {"action": "query", "prop": "coordinates", "titles": title, "redirects": 1,
                                        "format": "json", "formatversion": 2})
            for page in data.get("query", {}).get("pages", []):
                for c in page.get("coordinates") or []:
                    if c.get("globe", "earth") == "earth":
                        return [round(float(c["lat"]), 4), round(float(c["lon"]), 4)]
            return None
        found = at(name)
        return found or next((c for c in (at(r["title"]) for r in wiki_search(name, 3)) if c), None)
    found = _cached(f"place:{name}", WEEK, fetch)
    return (found[0], found[1]) if found else None


def powers(text: str) -> str:
    """Wikipedia's plain text loses its raised figures: '1.1×1017 joules' is 1.1×10^17 (written without spaces; a size
    like '3 × 105 mm' has them)."""
    return re.sub(r"(?<=\d)([×x])10([−–-]?[1-9]\d?)(?![\d,.]*\d)", lambda m: f"{m[1]}10^{m[2]}", text)


def wiki_excerpt(page: dict, words: str, limit: int = 12000) -> str:
    """The lead and the sections that share the most words with `words`, in article order, up to limit."""
    keys = {w for w in re.findall(r"[a-z]{4,}", words.lower())}
    sections = [(h, t) for h, t in page["sections"] if h.lower() not in SKIP_SECTIONS]
    if not sections:
        return ""
    lead, rest = sections[0], sections[1:]
    scored = sorted(range(len(rest)), key=lambda i: -sum(rest[i][1].lower().count(k) + 3 * rest[i][0].lower().count(k)
                                                         for k in keys))
    chosen, size = set(), len(lead[1])
    for i in scored:
        if size + len(rest[i][1]) > limit:
            continue
        chosen.add(i)
        size += len(rest[i][1])
    parts = [lead[1]] + [f"{rest[i][0]}: {rest[i][1]}" for i in sorted(chosen)]
    return clip(powers("\n\n".join(parts)), limit)


def clip(text: str, limit: int) -> str:
    """At most limit characters, ending on a whole sentence (so nothing quoted from it stops mid-word)."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(mark) for mark in (". ", ".\n", "! ", "? ", '." '))
    return cut[:end + 1] if end > limit // 2 else cut.rsplit(" ", 1)[0]


def _wikitext_plain(text: str) -> str:
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", text)      # [[a|b]] -> b
    text = re.sub(r"\[https?://\S+\s+([^\]]+)\]", "", text)           # external links (kept separately)
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"'{2,}", "", text)
    return " ".join(text.replace("()", "").split()).strip(" ;,")


def current_events(days: int = 3, today: date | None = None) -> list[dict]:
    """News items from Wikipedia's Current events portal for the last `days` days: date, section,
    the topics above the item, its text and its sources' links."""
    today = today or datetime.now(timezone.utc).date()
    items = []
    for back in range(days):
        day = today - timedelta(days=back)
        page = f"Portal:Current events/{day.year} {day:%B} {day.day}"

        def fetch(page=page):
            data = _get_json(WIKI_API, {"action": "parse", "page": page, "prop": "wikitext", "format": "json",
                                        "formatversion": 2})
            return (data.get("parse") or {}).get("wikitext") or ""
        try:
            wikitext = _cached(f"events:{page}", DAY / 4 if back == 0 else DAY, fetch)
        except requests.RequestException:
            continue
        section, parents = "", []
        for line in wikitext.splitlines():
            line = line.rstrip()
            m = re.match(r"^(?:'''|;)\s*(.+?)\s*(?:''')?$", line)
            if m and not line.startswith("*"):
                section = _wikitext_plain(m.group(1))
                parents = []
                continue
            m = re.match(r"^(\*+)\s*(.*)$", line)
            if not m:
                continue
            depth, body = len(m.group(1)), m.group(2)
            parents = parents[:depth - 1] + [_wikitext_plain(body)]
            links = [{"url": u, "outlet": _wikitext_plain(o).strip("() ")}
                     for u, o in re.findall(r"\[(https?://\S+)\s+([^\]]+)\]", body)]
            if links:
                items.append({"date": day.isoformat(), "section": section, "topics": [p for p in parents[:-1] if p],
                              "text": _wikitext_plain(body), "links": links})
    return items


def on_this_day(day: date | None = None, limit: int = 25, min_age: int = 30) -> list[dict]:
    """Events on this date at least min_age years ago (recent ones are too raw for a history case)."""
    day = day or datetime.now(timezone.utc).date()

    def fetch():
        data = _get_json(f"{WIKI_REST}/feed/onthisday/events/{day.month:02d}/{day.day:02d}")
        return [{"year": e.get("year"), "text": e.get("text", ""),
                 "pages": [p.get("normalizedtitle") or p.get("title") for p in e.get("pages", [])][:3]}
                for e in data.get("events", [])]
    events = _cached(f"onthisday:{day.month}-{day.day}", WEEK, fetch)
    return [e for e in events if isinstance(e["year"], int) and e["year"] <= day.year - min_age][:limit]


# --- news -------------------------------------------------------------------

def _gdelt(params: dict) -> dict:
    global _gdelt_last
    with _gdelt_lock:
        for attempt in range(2):
            wait = GDELT_SPACING - (time.monotonic() - _gdelt_last)
            if wait > 0:
                time.sleep(wait)
            _gdelt_last = time.monotonic()
            resp = _http().get(GDELT_API, params=params, timeout=TIMEOUT)
            if resp.status_code == 429 and attempt == 0:
                time.sleep(GDELT_SPACING * 2)
                continue
            resp.raise_for_status()
            try:
                return resp.json()
            except ValueError:  # GDELT answers plain text for a query it doesn't like
                raise RuntimeError(f"GDELT: {resp.text[:200]}")
    raise RuntimeError("GDELT is rate-limiting; try again in a minute")


def _feed(url: str) -> list[dict]:
    def fetch():
        resp = _http().get(url, timeout=TIMEOUT)
        resp.raise_for_status()
        root = _xml(resp.content)
        items = []
        for item in root.iter("item"):
            when = item.findtext("pubDate") or ""
            try:
                when = parsedate_to_datetime(when).astimezone(timezone.utc).isoformat() if when else ""
            except (TypeError, ValueError):
                when = ""
            items.append({"title": strip_markup(item.findtext("title") or ""), "url": (item.findtext("link") or "").strip(),
                          "summary": strip_markup(item.findtext("description") or "")[:400], "date": when})
        return items
    try:
        return _cached(f"feed:{url}", DAY / 12, fetch)
    except Exception:  # a feed that's down or moved is skipped
        return []


def feed_news(terms: str, days: int = 14, limit: int = 12) -> list[dict]:
    """Recent items from the news sites' feeds whose title or summary has most of the terms' words."""
    words = {w for w in re.findall(r"[a-z0-9]{3,}", terms.lower()) if w not in STOPWORDS}
    if not words:
        return []
    with ThreadPoolExecutor(max_workers=8) as pool:
        items = [i for feed in pool.map(_feed, FEEDS) for i in feed]
    since = datetime.now(timezone.utc) - timedelta(days=days)
    need = max(1, round(len(words) * 0.5))
    scored, seen = [], set()
    for item in items:
        if item["url"] in seen:  # the same story in two of a site's feeds
            continue
        seen.add(item["url"])
        text = f"{item['title']} {item['summary']}".lower()
        score = sum(1 for w in words if re.search(rf"\b{re.escape(w)}", text))
        fresh = not item["date"] or datetime.fromisoformat(item["date"]) >= since
        if score >= need and fresh and item["url"]:
            scored.append((score, item["date"], item))
    scored.sort(key=lambda s: (s[0], s[1]), reverse=True)  # most matching words, then newest
    return [item for _, _, item in scored][:limit]


def _skip(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    return not host or any(d in host for d in SKIP_DOMAINS)


def article(url: str) -> dict | None:
    """A page's main text, title, site and date; None if it can't be read, is too short or isn't on a public site."""
    import trafilatura

    def fetch():
        try:
            parts = urlparse(url)
            if parts.scheme not in ("http", "https") or parts.username or parts.password \
                    or parts.port not in (None, 80, 443):
                return None
            with _pages().get(url, timeout=TIMEOUT, stream=True) as resp:
                if resp.status_code != 200 or "html" not in resp.headers.get("content-type", ""):
                    return None
                page = _body(resp, MAX_PAGE, PAGE_SECONDS)
        except (requests.RequestException, ValueError):  # (ValueError: a malformed address)
            return None
        if not page:
            return None
        doc = trafilatura.bare_extraction(page, url=url, with_metadata=True, as_dict=True, include_comments=False,
                                          include_tables=False, favor_precision=True)
        text = (doc or {}).get("text") or ""
        if len(text) < MIN_ARTICLE:
            return None
        return {"url": url, "title": doc.get("title") or "", "site": doc.get("sitename") or urlparse(url).netloc,
                "date": doc.get("date") or "", "text": text}
    return _cached(f"article:{url}", WEEK, fetch)


def news(terms: str, days: int = 14, max_articles: int = 5, extra_urls: list[str] | None = None) -> dict:
    """Recent English articles about the terms, read in full: {"articles": [...], "error": str|None}.
    extra_urls (e.g. the Current events links) are read first."""
    found, error = [i["url"] for i in feed_news(terms, days)], None
    try:
        data = _cached(f"gdelt:{terms}:{days}", DAY / 4, lambda: _gdelt(
            {"query": f"{terms} sourcelang:english", "mode": "artlist", "maxrecords": 40, "format": "json",
             "timespan": f"{days}d", "sort": "hybridrel"}))
        found += [a.get("url") for a in data.get("articles", []) if a.get("url")]
    except Exception as e:  # GDELT is a best-effort extra
        error = f"GDELT: {e}"
    candidates, sites = [], set()
    for url in dict.fromkeys((extra_urls or []) + found):  # one article per site, in order
        site = urlparse(url).netloc.lower().removeprefix("www.")
        if not _skip(url) and site not in sites:
            candidates.append(url)
            sites.add(site)
    with ThreadPoolExecutor(max_workers=8) as pool:  # many sites are slow or refuse: ask several at once
        read = list(pool.map(article, candidates[:max_articles * 3]))
    return {"articles": [a for a in read if a][:max_articles], "error": error}


# --- research papers and fact sheets ---------------------------------------------

def _xml(content: bytes) -> ElementTree.Element:
    """Parsed XML from a public service, refused when it's huge or declares entities (which can expand without end)."""
    if len(content) > MAX_XML or b"<!ENTITY" in content.replace(b"\0", b"").upper():  # (UTF-16 has a zero in each letter)
        raise ValueError("refused: the XML is too large or declares entities")
    return ElementTree.fromstring(content)


def pubmed(terms: str, limit: int = 4) -> list[dict]:
    """The most relevant abstracts for the terms, reviews first: {"pmid", "title", "journal", "year", "review",
    "url", "text"}. NCBI's E-utilities need no key (at most 3 requests a second; each search makes two)."""
    def fetch():
        found = _get_json(f"{PUBMED_API}/esearch.fcgi", {
            "db": "pubmed", "term": f"({terms}) AND hasabstract", "retmax": limit * 3, "sort": "relevance",
            "retmode": "json", "tool": "research-reader"})
        ids = [i for i in (found.get("esearchresult") or {}).get("idlist", []) if str(i).isdigit()]
        if not ids:
            return []
        time.sleep(0.4)
        resp = _http().get(f"{PUBMED_API}/efetch.fcgi", params={"db": "pubmed", "id": ",".join(ids), "rettype": "abstract",
                                                                "retmode": "xml", "tool": "research-reader"}, timeout=TIMEOUT)
        resp.raise_for_status()
        papers = []
        for art in _xml(resp.content).iter("PubmedArticle"):
            pmid = (art.findtext(".//MedlineCitation/PMID") or "").strip()
            parts = []
            for block in art.iter("AbstractText"):
                text = " ".join("".join(block.itertext()).split())
                if text:
                    parts.append(f"{block.get('Label').capitalize()}: {text}" if block.get("Label") else text)
            if not pmid or not parts:
                continue
            kinds = {" ".join("".join(t.itertext()).split()).lower() for t in art.iter("PublicationType")}
            year = art.findtext(".//JournalIssue/PubDate/Year") or (art.findtext(".//JournalIssue/PubDate/MedlineDate") or "")[:4]
            title = art.find(".//ArticleTitle")
            papers.append({"pmid": pmid, "title": " ".join("".join(title.itertext()).split()) if title is not None else "",
                           "journal": " ".join((art.findtext(".//Journal/Title") or "").split()), "year": year,
                           "review": bool(kinds & {"review", "systematic review", "meta-analysis"}),
                           "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", "text": "\n".join(parts)})
        papers.sort(key=lambda p: not p["review"])  # (stable: relevance order within each kind)
        return papers[:limit]
    return _cached(f"pubmed:{terms}:{limit}", WEEK, fetch)


def nasa_facts(body: str) -> dict | None:
    """NASA's fact sheet for the Sun, the Moon or a planet: {"body", "title", "url", "text"}, its tables as plain lines
    ("Surface gravity (mean) (m/s^2) 9.820"; a comparison table's cells split by " | ": "Mass (10^24 kg) | 1,988,400. |
    5.9722 | 332,900."); None for anything else."""
    body = body.strip().lower()
    if body not in NASA_BODIES:
        return None
    url = f"{NASA_FACTS}/{body}fact.html"

    def fetch():
        resp = _http().get(url, timeout=TIMEOUT)
        resp.raise_for_status()
        page = resp.text[:1_000_000]
        def plain(bit: str, gap: str = " ") -> str:
            bit = re.sub(r"<sup>(.*?)</sup>", r"^\1", bit, flags=re.S | re.I)
            bit = re.sub(r"<sub>(.*?)</sub>", r"_\1", bit, flags=re.S | re.I)
            return html.unescape(re.sub(r"<[^>]+>", gap, bit))

        lines = []
        for heading, pre, table in re.findall(r"<h3>(.*?)</h3>|<pre>(.*?)</pre>|<table[^>]*>(.*?)</table>", page,
                                              flags=re.S | re.I):
            if heading:
                lines.append(f"{strip_markup(heading)}:")
            elif pre:
                lines += [" ".join(row.split()) for row in plain(pre, "").splitlines() if row.strip()]
            else:
                for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table, flags=re.S | re.I):
                    cells = [" ".join(plain(c).split()) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, flags=re.S | re.I)]
                    if any(cells):
                        lines.append(" | ".join(c for c in cells if c))
        title = strip_markup((re.search(r"<title>(.*?)</title>", page, flags=re.S | re.I) or [None, f"{body} fact sheet"])[1])
        return {"body": body, "title": title, "url": url, "text": "\n".join(lines)} if lines else None
    return _cached(f"nasa:{body}", WEEK * 4, fetch)


def country_name(code: str) -> str:
    """A country's name from its ISO alpha-3 code (the map's list); the code itself if unknown."""
    return {"USA": "the USA", "GBR": "the UK"}.get(code) or (country_codes().get(code) or code)


def country_codes() -> dict[str, str]:
    """ISO alpha-3 code -> name, for every country on the map."""
    global _countries
    if _countries is None:
        data = json.loads((ASSETS_DIR / "maps" / "countries.json").read_text(encoding="utf-8"))["countries"]
        _countries = {code: c.get("name") or code for code, c in data.items()}
    return _countries


_countries = None


# --- data -------------------------------------------------------------------

def data_series(key: str, countries: list[str], first_year: int = 1995) -> list[dict]:
    """One series per country: {"key", "country", "title", "unit", "points": [[year, value]], "source",
    "url", "forecast_from"} (IMF series include the IMF's forecasts from this year on)."""
    source, code, what, unit = DATA[key]
    countries = [c.upper() for c in countries if re.fullmatch(r"[A-Za-z]{3}", c or "")][:4]
    if not countries:
        return []
    this_year = datetime.now(timezone.utc).year
    if source == "imf":
        def fetch():
            return _get_json(f"{IMF_API}/{code}/{'/'.join(countries)}")
        values = (_cached(f"imf:{code}:{','.join(countries)}", WEEK, fetch).get("values") or {}).get(code) or {}
        out = []
        for c in countries:
            points = sorted([int(y), round(float(v), 2)] for y, v in (values.get(c) or {}).items()
                            if v is not None and int(y) >= first_year)
            if points:
                out.append({"key": key, "country": c, "title": what, "unit": unit, "points": points,
                            "source": SOURCE_NAMES["imf"], "url": f"https://www.imf.org/external/datamapper/{code}",
                            "forecast_from": this_year})
        return out

    def fetch():
        return _get_json(f"{WORLDBANK_API}/country/{';'.join(countries)}/indicator/{code}",
                         {"format": "json", "date": f"{first_year}:{this_year}", "per_page": 2000})
    data = _cached(f"wb:{code}:{','.join(countries)}:{first_year}", WEEK, fetch)
    rows = data[1] if isinstance(data, list) and len(data) > 1 and data[1] else []
    out = []
    for c in countries:
        points = sorted([int(r["date"]), round(float(r["value"]), 2)] for r in rows
                        if r.get("countryiso3code") == c and r.get("value") is not None)
        if points:
            out.append({"key": key, "country": c, "title": what, "unit": unit, "points": points,
                        "source": SOURCE_NAMES["worldbank"], "url": f"https://data.worldbank.org/indicator/{code}",
                        "forecast_from": None})
    return out


# --- photos -----------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("what", choices=["wiki", "search", "events", "onthisday", "news", "data", "pubmed", "nasa"])
    parser.add_argument("args", nargs="*")
    parser.add_argument("--days", type=int)
    parser.add_argument("--date")
    args = parser.parse_args()
    try:
        if args.what == "wiki":
            page = wiki_page(" ".join(args.args))
            result = page and {**page, "sections": [(h, t[:200] + "...") for h, t in page["sections"]]}
        elif args.what == "search":
            result = wiki_search(" ".join(args.args))
        elif args.what == "events":
            result = current_events(args.days or 3)
        elif args.what == "onthisday":
            result = on_this_day(date.fromisoformat(args.date) if args.date else None)
        elif args.what == "news":
            got = news(" ".join(args.args), args.days or 14)
            result = {**got, "articles": [{**a, "text": a["text"][:300] + "..."} for a in got["articles"]]}
        elif args.what == "data":
            result = data_series(args.args[0], args.args[1:])
        elif args.what == "pubmed":
            result = [{**p, "text": p["text"][:400] + "..."} for p in pubmed(" ".join(args.args))]
        else:
            result = nasa_facts(args.args[0])
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=1, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
