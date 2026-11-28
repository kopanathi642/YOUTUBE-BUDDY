"""Reading public web pages and feeds for Growth automations — safely.

Everything fetched here is untrusted data. Guards:
- only http/https, ports 80/443 (any port when AUTOMATION_ALLOW_PRIVATE=1, for local tests);
- the host must resolve to public addresses only (no localhost, private LAN, link-local, cloud metadata, multicast…),
  re-checked on every redirect (at most 3), and the connection goes to the address that was checked;
- at most 2 MB read, 15 s timeout, a clear user agent;
- HTML is reduced to text, title, description and links; scripts and styles are dropped, nothing is executed.
"""
from __future__ import annotations

import html
import ipaddress
import json
import os
import re
import socket
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit
from xml.etree import ElementTree as ET

import httpx

UA = "Mozilla/5.0 (compatible; YouTubeBuddyAutomation/1.0; +https://youtubebuddy.com)"
MAX_BYTES = 2_000_000
TIMEOUT = 15


class FetchError(Exception):
    pass


def _allow_private() -> bool:
    return os.environ.get("AUTOMATION_ALLOW_PRIVATE") == "1"


def _public_ip(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped:
        a = a.ipv4_mapped
    return a.is_global and not (a.is_multicast or a.is_reserved or a.is_loopback or a.is_link_local or a.is_private)


def check_url(url: str) -> tuple[str, str, int]:
    """Validate a URL; return (url, a checked IP to connect to, port). Raises FetchError with a plain reason."""
    url = (url or "").strip()
    if len(url) > 2000:
        raise FetchError("That link is too long")
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    p = urlsplit(url)
    if p.scheme.lower() not in ("http", "https") or not p.hostname:
        raise FetchError("Only http:// and https:// links can be read")
    if p.username or p.password:
        raise FetchError("Links with a username or password are not allowed")
    port = p.port or (443 if p.scheme.lower() == "https" else 80)
    if port not in (80, 443) and not _allow_private():
        raise FetchError("Only standard web ports (80 and 443) can be read")
    try:
        infos = socket.getaddrinfo(p.hostname, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError):
        raise FetchError(f"Could not find the website “{p.hostname}”")
    ips = [i[4][0] for i in infos]
    if not ips:
        raise FetchError(f"Could not find the website “{p.hostname}”")
    if not _allow_private() and not all(_public_ip(ip) for ip in ips):
        raise FetchError("That address points inside a private network, which automations may not read")
    return urlunsplit((p.scheme.lower(), p.netloc, p.path or "/", p.query, "")), ips[0], port


@dataclass
class Page:
    url: str
    status: int
    content_type: str
    body: bytes
    final_url: str = ""
    headers: dict = field(default_factory=dict)

    @property
    def text(self) -> str:
        m = re.search(r"charset=([\w-]+)", self.content_type or "")
        try:
            return self.body.decode(m.group(1) if m else "utf-8", "replace")
        except LookupError:
            return self.body.decode("utf-8", "replace")


def get(url: str, *, accept: str = "*/*", params: dict | None = None) -> Page:
    """GET a public URL with the guards above. Follows up to 3 redirects, re-checking each hop."""
    if params:
        url = str(httpx.URL(url, params=params))
    cur = url
    for _ in range(4):
        cur, ip, port = check_url(cur)
        p = urlsplit(cur)
        try:
            # Connect to the address we checked (no second DNS lookup), while TLS and the Host header use the real name.
            transport = httpx.HTTPTransport(retries=0)
            with httpx.Client(transport=transport, timeout=TIMEOUT, follow_redirects=False,
                              headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "en-IN,en;q=0.9,hi;q=0.6"}) as c:
                req = c.build_request("GET", cur)
                req.extensions["sni_hostname"] = p.hostname
                pinned = req.url.copy_with(host=ip if ":" not in ip else f"[{ip}]") if not _allow_private() else req.url
                req.url = pinned
                req.headers["Host"] = p.netloc
                r = c.send(req, stream=True)
                try:
                    if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                        cur = urljoin(cur, r.headers["location"])
                        continue
                    buf = bytearray()
                    for chunk in r.iter_bytes():
                        buf += chunk
                        if len(buf) > MAX_BYTES:
                            break
                    return Page(url=url, status=r.status_code, content_type=r.headers.get("content-type", ""), body=bytes(buf[:MAX_BYTES]),
                                final_url=cur, headers=dict(r.headers))
                finally:
                    r.close()
        except httpx.HTTPError as e:
            raise FetchError(f"Could not reach {p.hostname} ({type(e).__name__})")
    raise FetchError("Too many redirects")


def get_ok(url: str, **kw) -> Page:
    pg = get(url, **kw)
    if pg.status == 404:
        raise FetchError("The page was not found (404)")
    if pg.status in (401, 403):
        raise FetchError(f"The website refused access ({pg.status})")
    if pg.status == 429:
        raise FetchError("The website is rate-limiting us (429) — try a slower schedule")
    if pg.status >= 400:
        raise FetchError(f"The website answered with an error ({pg.status})")
    return pg


# ------------------------------------------------------------------ HTML → text
class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template", "iframe", "head"}
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "header", "footer", "blockquote"}

    def __init__(self, base: str):
        super().__init__(convert_charrefs=True)
        self.base, self.skip, self.parts, self.title, self.desc, self.links = base, 0, [], "", "", []
        self._in_title, self._a, self._atext, self.headings, self._h = False, None, [], [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.SKIP:
            self.skip += 1
            if tag == "head":
                self.skip -= 1   # keep reading <title>/<meta> inside head
        if tag == "title":
            self._in_title = True
        if tag == "meta" and (a.get("name") or a.get("property") or "").lower() in ("description", "og:description") and not self.desc:
            self.desc = (a.get("content") or "").strip()[:500]
        if tag == "a" and a.get("href") and not self.skip:
            self._a, self._atext = urljoin(self.base, a["href"]), []
        if tag in ("h1", "h2", "h3") and not self.skip:
            self._h = []
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and tag != "head" and self.skip:
            self.skip -= 1
        if tag == "title":
            self._in_title = False
        if tag == "a" and self._a:
            t = " ".join("".join(self._atext).split())
            if t and self._a.startswith(("http://", "https://")):
                self.links.append({"text": t[:200], "url": self._a[:1000]})
            self._a = None
        if tag in ("h1", "h2", "h3") and self._h is not None:
            t = " ".join("".join(self._h).split())
            if t:
                self.headings.append(t[:200])
            self._h = None
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if self.skip:
            return
        self.parts.append(data)
        if self._a is not None:
            self._atext.append(data)
        if self._h is not None:
            self._h.append(data)


def html_page(pg: Page) -> dict:
    p = _Text(pg.final_url or pg.url)
    try:
        p.feed(pg.text)
    except Exception:  # noqa: BLE001 — broken HTML still gives whatever was read
        pass
    lines = [" ".join(x.split()) for x in "".join(p.parts).split("\n")]
    text = "\n".join(x for x in lines if x)
    return {"title": " ".join(p.title.split())[:300], "description": p.desc, "text": text[:20000], "links": p.links[:500], "headings": p.headings[:100]}


def strip_html(s: str) -> str:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s or "", flags=re.S | re.I)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


# ------------------------------------------------------------------ feeds
def _dt(s: str | None) -> str | None:
    if not s:
        return None
    s = s.strip()
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).isoformat()


def parse_feed(body: bytes, base: str = "") -> list[dict]:
    """RSS 2.0 or Atom → items {title, url, text, published_at, extra}. Raises FetchError if it isn't a feed."""
    head = body[:5000].lower()
    if (b"<!doctype html" in head or b"<html" in head) and b"<rss" not in head and b"<feed" not in head and b"<rdf" not in head:
        raise FetchError("That link is a web page, not a feed — use the “Any web page” box, or find the site's RSS link")
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise FetchError("That link is not a readable RSS or Atom feed")
    items = []
    local = lambda t: t.rsplit("}", 1)[-1]  # noqa: E731
    entries = [e for e in root.iter() if local(e.tag) in ("item", "entry")]
    for e in entries[:200]:
        d = {local(c.tag): c for c in e}
        title = strip_html((d.get("title").text if d.get("title") is not None else "") or "")
        link = ""
        for c in e:
            if local(c.tag) == "link":
                link = (c.get("href") or c.text or "").strip()
                if c.get("rel") in (None, "alternate"):
                    break
        text = ""
        for k in ("description", "summary", "content", "encoded"):
            if d.get(k) is not None and (d[k].text or "").strip():
                text = strip_html(d[k].text)
                break
        pub = None
        for k in ("pubDate", "published", "updated", "date"):
            if d.get(k) is not None and d[k].text:
                pub = _dt(d[k].text)
                break
        extra = {}
        for c in e:   # e.g. Google Trends ht:approx_traffic, YouTube yt:videoId
            n = local(c.tag)
            if n in ("approx_traffic", "videoId", "channelId", "author", "comments") and (c.text or "").strip():
                extra[n] = c.text.strip()[:200]
            if n == "author" and len(c):
                nm = next((x.text for x in c if local(x.tag) == "name"), None)
                if nm:
                    extra["author"] = nm.strip()[:200]
        items.append({"title": title[:300], "url": urljoin(base, link)[:1000] if link else "", "text": text[:3000],
                      "published_at": pub, **({"extra": extra} if extra else {})})
    return items


def json_items(pg: Page, path: str = "") -> list[dict]:
    try:
        data = json.loads(pg.text)
    except ValueError:
        raise FetchError("The page did not return valid JSON")
    for part in [x for x in (path or "").split(".") if x]:
        if isinstance(data, dict):
            data = data.get(part)
        elif isinstance(data, list) and part.isdigit() and int(part) < len(data):
            data = data[int(part)]
        else:
            data = None
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise FetchError("Nothing found at that JSON path")
    out = []
    for x in data[:200]:
        if isinstance(x, dict):
            x = x.get("data", x) if isinstance(x.get("data"), dict) else x   # Reddit-style {kind, data}
            title = next((str(x[k]) for k in ("title", "name", "headline", "text") if x.get(k)), "")
            url = next((str(x[k]) for k in ("url", "link", "href", "permalink") if x.get(k)), "")
            out.append({"title": title[:300], "url": url[:1000], "text": json.dumps(x, ensure_ascii=False)[:3000], "published_at": None})
        else:
            out.append({"title": str(x)[:300], "url": "", "text": "", "published_at": None})
    return out
