"""Public HTTPS search and document reading for the staging research worker."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import time
from urllib.parse import parse_qs, quote, urlencode, urljoin, urlsplit, urlunsplit

from .contracts import save

AGENT = "Mozilla/5.0 (compatible; BriefGenerator/0.1; +https://github.com/Suterz/brief-generator)"


def public_url(url):
    parts = urlsplit(url)
    host = parts.hostname
    if (parts.scheme != "https" or not host or parts.netloc.casefold() != host.casefold()
            or not re.fullmatch(r"[a-z0-9.-]+", host) or "." not in host
            or any(ord(c) <= 32 or ord(c) == 127 or c == "\\" for c in url)):
        raise ValueError("requires a public HTTPS host without credentials or a custom port")
    return urlunsplit(parts._replace(netloc=host, fragment=""))


def public_addresses(host):
    addresses = list(dict.fromkeys(row[4][0] for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)))
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global or ip.is_multicast or ip.is_reserved or (ip.version == 6 and ip.is_site_local):
            raise ValueError("host resolves to a non-public address")
    if not addresses:
        raise ValueError("host has no addresses")
    return sorted(addresses, key=lambda ip: ":" in ip)


def download(url, limit, types, headers=None, body=None):
    """Connect to a vetted DNS answer while retaining SNI and TLS verification."""
    deadline = time.monotonic() + 18
    for _ in range(5):
        try:
            url = public_url(url)
            parts = urlsplit(url)
            addresses = public_addresses(parts.hostname)
            if time.monotonic() >= deadline:
                return {"error": "fetch_timeout", "page": url}
            connection = http.client.HTTPSConnection(parts.hostname, timeout=8)

            def connect(_address, timeout, source_address):
                for address in addresses:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("fetch deadline")
                    try:
                        return socket.create_connection((address, 443), min(remaining, timeout), source_address)
                    except OSError as error:
                        last = error
                raise last

            connection._create_connection = connect
            try:
                target = urlunsplit(("", "", quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~"),
                                     quote(parts.query, safe="%&=@+/?;:,-._~"), ""))
                connection.request("POST" if body else "GET", target, body=body,
                                   headers={"User-Agent": AGENT, **(headers or {})})
                with connection.getresponse() as response:
                    if response.status in (301, 302, 303, 307, 308) and response.getheader("Location"):
                        if headers:
                            return {"error": "credentialed redirect refused", "page": url}
                        url = urljoin(url, response.getheader("Location"))
                        continue
                    if response.status != 200:
                        return {"error": f"http_{response.status}", "page": url}
                    mime = response.headers.get_content_type()
                    if mime not in types:
                        return {"error": f"unsupported MIME {mime}", "page": url}
                    data = bytearray()
                    while len(data) <= limit and time.monotonic() < deadline:
                        chunk = response.read1(min(65536, limit + 1 - len(data)))
                        if not chunk:
                            return {"page": url, "data": bytes(data), "mime": mime,
                                    "charset": response.headers.get_content_charset() or "utf-8"}
                        data.extend(chunk)
                    return {"error": "document exceeds byte or time limit", "page": url}
            finally:
                connection.close()
        except (ValueError, OSError, http.client.HTTPException) as error:
            return {"error": f"{type(error).__name__}: {error}", "page": url}
    return {"error": "redirect limit", "page": url}


class SearchResults(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.field = None
        self.challenge = False
        self.next_form = False
        self.next_fields = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if tag == "form" and "anomaly" in attrs.get("action", ""):
            self.challenge = True
        if tag == "form":
            self.next_form = ("next_form" in classes and attrs.get("action") == "/lite/"
                              and attrs.get("method", "").lower() == "post")
        if self.next_form and tag == "input" and attrs.get("type") == "hidden":
            name = attrs.get("name")
            if name in {"q", "s", "nextParams", "v", "o", "dc", "api", "vqd", "kl"}:
                self.next_fields[name] = attrs.get("value", "")
        if tag == "a" and "result-link" in classes:
            url = attrs.get("href", "")
            parsed = urlsplit(url)
            if parsed.hostname == "duckduckgo.com" and parsed.path == "/l/":
                url = parse_qs(parsed.query).get("uddg", [""])[0]
            self.rows.append({"url": url, "title": "", "snippet": ""})
            self.field = "title"
        if tag == "td" and "result-snippet" in classes and self.rows:
            self.field = "snippet"

    def handle_endtag(self, tag):
        if tag == "form":
            self.next_form = False
        if (tag, self.field) in (("a", "title"), ("td", "snippet")):
            self.field = None

    def handle_data(self, data):
        if self.field:
            self.rows[-1][self.field] += data


def search(query, provider, cursor=None):
    cursor = cursor or {}
    next_page = None
    offset = cursor.get("offset", 0)
    if provider == "web":
        key = os.getenv("BRAVE_SEARCH_API_KEY")
        if key:
            endpoint = "https://api.search.brave.com/res/v1/web/search?" + urlencode(
                {"q": query, "count": 10, "offset": offset})
            response = download(endpoint, 512000, {"application/json"}, {"X-Subscription-Token": key})
            if "error" in response:
                return {"provider": "brave", **response}
            payload = json.loads(response["data"])
            raw = [{"url": row["url"], "title": row["title"], "snippet": row.get("description", "")}
                   for row in payload.get("web", {}).get("results", [])]
            if offset < 9 and payload.get("query", {}).get("more_results_available"):
                next_page = {"offset": offset + 1}
            provider = "brave"
        else:
            endpoint = "https://lite.duckduckgo.com/lite/"
            if cursor.get("form"):
                form = {**cursor["form"], "q": query}
                response = download(endpoint, 512000, {"text/html"},
                                    {"Content-Type": "application/x-www-form-urlencoded"},
                                    urlencode(form).encode())
            else:
                response = download(endpoint + "?" + urlencode({"q": query}), 512000, {"text/html"})
            if "error" in response:
                return {"provider": "duckduckgo-lite", **response}
            page = SearchResults()
            page.feed(response["data"].decode(response["charset"], errors="replace"))
            if page.challenge:
                return {"provider": "duckduckgo-lite", "error": "provider challenge"}
            raw, provider = page.rows, "duckduckgo-lite"
            page_start = page.next_fields.get("s", "")
            if page_start.isascii() and page_start.isdecimal() and len(page_start) <= 4 and int(page_start) > offset:
                next_page = {"offset": int(page_start), "form": page.next_fields}
    else:
        endpoint = "https://en.wikipedia.org/w/api.php?" + urlencode(
            {"action": "query", "format": "json", "list": "search", "srsearch": query, "srlimit": 6,
             "sroffset": offset})
        response = download(endpoint, 512000, {"application/json"})
        if "error" in response:
            return {"provider": "wikimedia", **response}
        payload = json.loads(response["data"])
        raw = [{"title": row["title"], "snippet": re.sub(r"<[^>]+>", "", row.get("snippet", "")),
                "url": "https://en.wikipedia.org/wiki/" + quote(row["title"].replace(" ", "_"), safe="()")}
               for row in payload.get("query", {}).get("search", [])]
        if "sroffset" in payload.get("continue", {}):
            next_page = {"offset": payload["continue"]["sroffset"]}
    admitted, rejected, seen = [], [], set()
    for rank, row in enumerate(raw, 1):
        candidate = {**row, "rank": rank}
        try:
            url = public_url(row["url"])
            if url in seen:
                raise ValueError("duplicate URL")
            seen.add(url)
            admitted.append({**candidate, "url": url, "title": " ".join(row["title"].split())[:180],
                             "snippet": " ".join(row["snippet"].split())[:350]})
        except ValueError as error:
            rejected.append({**candidate, "reason": str(error)})
    return {"provider": provider, "raw": raw, "admitted": admitted, "rejected": rejected,
            "next_page": next_page}


class Article(HTMLParser):
    blocks = {"p", "h1", "h2", "h3", "h4", "li", "tr", "dt", "dd", "div", "section", "br", "table", "title"}
    hidden = {"script", "style", "nav", "footer", "aside", "noscript", "svg", "form"}

    def __init__(self):
        super().__init__()
        self.skip = []
        self.parts = []
        self.link = None
        self.links = []
        self.headings = []
        self.heading = None

    def handle_starttag(self, tag, attrs):
        if tag in self.hidden:
            self.skip.append(tag)
        if self.skip:
            return
        if tag in self.blocks:
            self.parts.append("\n")
        if tag in {"h1", "h2", "h3", "h4"}:
            self.heading = (tag, [])
        if tag in {"th", "td"}:
            self.parts.append(" | ")
        if tag == "a":
            self.link = (dict(attrs).get("href", ""), [])

    def handle_endtag(self, tag):
        if self.skip:
            if self.skip[-1] == tag:
                self.skip.pop()
            return
        if tag in self.blocks:
            self.parts.append("\n")
        if tag == "a" and self.link:
            self.links.append((self.link[0], " ".join("".join(self.link[1]).split())))
            self.link = None
        if self.heading and self.heading[0] == tag:
            self.headings.append(" ".join("".join(self.heading[1]).split()))
            self.heading = None

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(re.sub(r"\s+", " ", data))
            if self.link:
                self.link[1].append(data)
            if self.heading:
                self.heading[1].append(data)


def open_page(url, store):
    response = download(url, 3 * 1024 * 1024, {"text/html", "text/plain", "application/pdf"})
    if "error" in response:
        return response
    raw = response["data"]
    links = {}
    titles = []
    if response["mime"] == "application/pdf":
        try:
            text = subprocess.run(["pdftotext", "-f", "1", "-l", "32", "-layout", "-", "-"],
                                  input=raw, capture_output=True, check=True, timeout=15).stdout.decode()
        except (OSError, subprocess.SubprocessError, UnicodeError):
            return {"error": "PDF has no readable text", "page": response["page"]}
    else:
        try:
            text = raw.decode(response["charset"], errors="replace")
        except LookupError:
            text = raw.decode("utf-8", errors="replace")
        if response["mime"] == "text/html":
            parser = Article()
            parser.feed(text)
            text = "".join(parser.parts)
            titles = parser.headings
            for href, label in parser.links:
                try:
                    link = public_url(urljoin(response["page"], href))
                    if link != response["page"]:
                        links.setdefault(link, label[:150])
                except ValueError:
                    continue
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    truncation = {"characters_available": len(text), "character_limit": 350000,
                  "pdf_pages_read_limit": 32 if response["mime"] == "application/pdf" else None}
    text = text[:350000]
    if not text:
        return {"error": "no readable article text", "page": response["page"]}
    digest = sha256(raw).hexdigest()
    (store / f"{digest}.raw").write_bytes(raw)
    headings = []
    cursor = 0
    for title in titles:
        match = re.search(r"(?m)^" + re.escape(title) + r"$", text[cursor:]) if title else None
        if match:
            headings.append({"start": cursor + match.start(), "text": title})
            cursor += match.end()
    return {"page": response["page"], "text": text, "sha256": digest,
            "publisher": urlsplit(response["page"]).hostname, "links": links,
            "retrieved": datetime.now(timezone.utc).date().isoformat(), "truncation": truncation,
            "headings": headings}


def sections(text, size=1650):
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            split = text.rfind("\n", start + size // 2, end)
            if split >= 0:
                end = split + 1
        yield start, end
        start = end


def probe(query, out):
    out.mkdir(parents=True, exist_ok=False)
    result = search(query, "web")
    save(out / "search.json", {"query": query, **result})
    leads = result.get("admitted", [])[:4]
    with ThreadPoolExecutor(max_workers=4) as executor:
        pages = list(executor.map(lambda row: open_page(row["url"], out), leads))
    report = {"query": query, "provider": result["provider"], "raw_hits": len(result.get("raw", [])),
              "admitted": result.get("admitted", []), "rejected": result.get("rejected", []),
              "error": result.get("error"), "opens": []}
    words = set(re.findall(r"[a-z]{4,}", query.lower()))
    for lead, page in zip(leads, pages, strict=True):
        save(out / f"open-{lead['rank']}.json", {"input": lead["url"], "result": page})
        entry = {key: page[key] for key in ("page", "error", "sha256") if key in page}
        if "text" in page:
            text = page["text"]
            a, b = max(sections(text), key=lambda span: len(words & set(re.findall(r"[a-z]{4,}", text[slice(*span)].lower()))))
            entry["readable_section"] = text[a:b]
        report["opens"].append(entry)
    save(out / "summary.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
