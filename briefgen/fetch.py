#!/usr/bin/env python3
"""Opt-in publisher broker. Exact allowlisted hosts, no redirects or ambient proxies."""
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import hashlib
from html import unescape
from html.parser import HTMLParser
import json
import os
import re
import subprocess
from socket import timeout
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from xml.etree import ElementTree


class PublisherPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks = []
        self.hidden = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.hidden.append(tag)
        if tag == "a" and (link := dict(attrs).get("href")):
            self.links.append(link)

    def handle_endtag(self, tag):
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.chunks.append(" ".join(data.split()))


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PublisherRedirects(HTTPRedirectHandler):
    max_redirections = 3

    def __init__(self, permitted):
        self.permitted = permitted

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        location = urlsplit(newurl)
        if location.scheme != "https" or location.netloc != location.hostname or location.hostname not in self.permitted:
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, *, limit, types, permitted, redirects=False):
    parsed = urlsplit(url)
    agent = os.getenv("DAILY_HTTP_AGENT")
    if (parsed.scheme != "https" or parsed.netloc != parsed.hostname or parsed.hostname not in permitted
            or not agent):
        return {"error": "publisher_not_configured", "requests": 0}
    redirect_handler = PublisherRedirects(permitted) if redirects else NoRedirects()
    opener = build_opener(ProxyHandler({}), redirect_handler)
    request = Request(url, headers={"User-Agent": agent})
    for attempt in (1, 2):
        try:
            with opener.open(request, timeout=12) as response:
                mime = response.headers.get_content_type()
                data = response.read(limit + 1)
                if len(data) > limit or mime not in types:
                    return {"error": "unsupported_document", "requests": attempt}
                return {"data": data, "page": response.url, "requests": attempt, "mime": mime,
                        "charset": response.headers.get_content_charset() or "utf-8"}
        except HTTPError as error:
            if error.code not in {500, 502, 503, 504} or error.headers.get("Retry-After"):
                return {"error": f"http_{error.code}", "requests": attempt}
        except (timeout, URLError):
            pass
    return {"error": "inaccessible", "requests": 2}


def fetch(url, store):
    hosts = json.loads(os.environ.get("DAILY_PUBLISHERS", "{}"))
    response = download(url, limit=3*1024*1024, types={"text/plain", "text/html", "application/pdf"},
                        permitted=hosts, redirects=True)
    if "error" in response:
        return response
    data = response.pop("data")
    charset = response.pop("charset")
    mime = response.pop("mime")
    links = []
    if mime == "application/pdf":
        try:
            pdf = subprocess.run(["pdftotext", "-f", "1", "-l", "32", "-layout", "-", "-"], input=data,
                                 capture_output=True, check=True, timeout=15)
        except (OSError, subprocess.SubprocessError):
            return {"error": "pdf_extraction_failed", "requests": response["requests"]}
        pages = pdf.stdout.decode(errors="replace").split("\f")
        text = "\n\n".join(f"[PDF page {i}]\n{body}" for i, body in enumerate(pages, 1) if body.strip())
    else:
        text = data.decode(charset, errors="replace")
    if mime == "text/html":
        parser = PublisherPage()
        parser.feed(text)
        text = "\n".join(parser.chunks)
        links = list(dict.fromkeys(urljoin(url, link).split("#")[0] for link in parser.links))
        links = [link for link in links if urlsplit(link).hostname in hosts and link != url][:20]
    sha = hashlib.sha256(data).hexdigest()
    (store / f"{sha}.raw").write_bytes(data)
    return {**response, "text": text[:350000], "links": links,
            "publisher": hosts[urlsplit(response["page"]).hostname],
            "retrieved": datetime.now(timezone.utc).date().isoformat(),
            "sha256": sha}


def crossref(query):
    params = urlencode({"query.bibliographic": query, "rows": 5, "select": "title,URL,resource,link"})
    response = download("https://api.crossref.org/v1/works?" + params, limit=128*1024,
                        types={"application/json"}, permitted={"api.crossref.org"})
    if "error" in response:
        return response
    hosts = json.loads(os.environ.get("DAILY_PUBLISHERS", "{}"))
    links = []
    for item in json.loads(response["data"])["message"]["items"]:
        primary = item.get("resource", {}).get("primary", {}).get("URL", "")
        for candidate in [primary, item.get("URL", ""), *(row.get("URL", "") for row in item.get("link", []))]:
            if urlsplit(candidate).hostname in hosts and candidate not in links:
                links.append({"url": candidate, "title": next(iter(item.get("title", [])), candidate)})
    return {"pages": links, "requests": response["requests"], "provider": "Crossref"}


def wikimedia(query):
    host = "en.wikipedia.org"
    base = f"https://{host}/w/api.php?"

    def api(**fields):
        params = urlencode({"action": "query", "format": "json", "formatversion": 2, **fields})
        result = download(base + params, limit=256*1024, types={"application/json"}, permitted={host})
        return result, json.loads(result["data"]) if "data" in result else {}

    first, reply = api(list="search", srsearch=query, srlimit=3)
    if "error" in first:
        return first
    titles = [row["title"] for row in reply["query"]["search"]]
    if not titles:
        return {"pages": [], "requests": first["requests"], "provider": "Wikimedia"}
    second, reply = api(titles="|".join(titles), prop="extlinks", ellimit=65)
    domains = json.loads(os.environ.get("DAILY_PUBLISHERS", "{}"))
    pages = []
    for row in reply.get("query", {}).get("pages", []):
        for ref in row.get("extlinks", []):
            url = ref.get("url") or ref.get("*", "")
            if url.startswith("http://"):
                url = "https://" + url.removeprefix("http://")
            if urlsplit(url).hostname in domains:
                pages.append({"url": url, "title": f"Reference from {row['title']}"})
    return {"pages": pages, "requests": first["requests"]+second["requests"], "provider": "Wikimedia"}


def brave(query):
    host = "api.search.brave.com"
    token = os.getenv("BRAVE_SEARCH_API_KEY")
    if not token:
        return {"error": "unconfigured", "requests": 0}
    url = f"https://{host}/res/v1/web/search?" + urlencode({"q": query, "count": 12})
    opener = build_opener(ProxyHandler({}), NoRedirects())
    req = Request(url, headers={"X-Subscription-Token": token, "Accept": "application/json"})
    try:
        with opener.open(req, timeout=12) as response:
            result = json.loads(response.read(256*1024))
    except (OSError, ValueError) as error:
        return {"error": f"search_unavailable_{getattr(error, 'code', 'response')}", "requests": 1}
    domains = json.loads(os.environ.get("DAILY_PUBLISHERS", "{}"))
    pages = [{"url": row["url"], "title": row["title"]} for row in result.get("web", {}).get("results", [])
             if urlsplit(row["url"]).hostname in domains]
    return {"pages": pages, "requests": 1, "provider": "Brave"}


def openstax_contents(book):
    """Read the public catalogue embedded in a textbook's preface."""
    host = "openstax.org"
    base = f"https://{host}/books/{book}/pages/"
    response = download(base + "preface", limit=1024*1024, types={"text/html"}, permitted={host})
    if "data" not in response:
        return [], {"book": book, "requests": response["requests"], "error": response["error"]}
    body = response["data"].decode(response["charset"], errors="replace")
    after_marker = body.partition("window.__PRELOADED_STATE__ = ")[2]
    try:
        state, _ = json.JSONDecoder().raw_decode(after_marker)
        tree = state["content"]["book"]["tree"]["contents"]
    except (KeyError, TypeError, ValueError):
        return [], {"book": book, "requests": response["requests"], "error": "contents_unavailable"}

    results = []
    nodes = list(tree) if isinstance(tree, list) else []
    while nodes and len(results) < 600:
        node = nodes.pop()
        if not isinstance(node, dict):
            continue
        nested = node.get("contents")
        if isinstance(nested, list):
            nodes.extend(nested)
        slug, title = node.get("slug"), node.get("title")
        if (node.get("toc_type") == "book-content" and isinstance(slug, str)
                and re.fullmatch(r"[a-z0-9-]+", slug) and isinstance(title, str)):
            name = " ".join(unescape(re.sub(r"<[^>]+>", "", title)).split())
            if name:
                results.append((base + slug, name))
    return results, {"book": book, "requests": response["requests"], "entries": len(results)}


def textbook_leads(query, books):
    def terms(value):
        common = {"and", "the", "with", "from", "what", "which", "how", "compare", "different"}
        return {word.removesuffix("s") for word in re.findall(r"[a-z]{3,}", value.casefold())
                if word not in common}

    with ThreadPoolExecutor(max_workers=4) as pool:
        catalogues = list(pool.map(openstax_contents, books))
    wanted = terms(query)
    scored = []
    for entries, _ in catalogues:
        for url, title in entries:
            words = terms(title)
            if hits := wanted & words:
                scored.append((len(hits)**2 / (1 + len(words)), url, title))
    return scored, [receipt for _, receipt in catalogues]


def publisher_index(query):
    """Find leads on configured public publisher indexes, without topic URLs."""
    domains = json.loads(os.environ.get("DAILY_PUBLISHERS", "{}"))
    indexed = json.loads(os.environ.get("BRIEFGEN_INDEX_HOSTS", "[]"))
    keywords = set(re.findall(r"[a-z]{4,}", query.casefold()))
    common = {"with", "that", "from", "does", "what", "which", "when", "where", "show", "explain"}
    keywords -= common
    xml_types = {"application/xml", "text/xml"}

    def sitemap(host, url):
        result = download(url, limit=640*1024, types=xml_types, permitted={host})
        if "data" not in result:
            return [], 0, result["requests"]
        try:
            root = ElementTree.fromstring(result["data"])
        except ElementTree.ParseError:
            return [], 0, result["requests"]
        return [element.text for element in root.iter() if element.tag.rsplit("}", 1)[-1] == "loc"
                and element.text and urlsplit(element.text).hostname == host], 1, result["requests"]

    def discover(host):
        urls, healthy, requests = sitemap(host, f"https://{host}/sitemap.xml")
        nested = [url for url in urls if any(word in url.casefold() for word in ("blogs", "todayinenergy", "article"))
                  and urlsplit(url).path.endswith(".xml")][:2]
        for url in nested:
            more, ok, calls = sitemap(host, url)
            urls.extend(more)
            healthy += ok
            requests += calls
        return urls, healthy, requests

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(discover, [host for host in indexed[:8] if host in domains]))
    scored = []
    for urls, _, _ in results:
        for url in set(urls):
            path = urlsplit(url).path
            hits = keywords & set(re.findall(r"[a-z]{4,}", path.casefold()))
            if len(hits) >= 2 and not path.endswith(".xml"):
                scored.append((len(hits), url, " ".join(re.findall(r"[A-Za-z]+", path.rsplit("/", 1)[-1]))))
    textbooks = []
    if not scored and "openstax.org" in domains and "openstax.org" in indexed[:8]:
        books = json.loads(os.getenv("BRIEFGEN_OPENSTAX_BOOKS", "[]"))
        if not isinstance(books, list):
            raise ValueError("BRIEFGEN_OPENSTAX_BOOKS must be an array of book slugs")
        books = list(dict.fromkeys(book for book in books
                                   if isinstance(book, str) and re.fullmatch(r"[a-z0-9-]+", book)))[:4]
        if books:
            scored, textbooks = textbook_leads(query, books)
    return {"pages": [{"url": url, "title": title} for _, url, title in sorted(scored, reverse=True)[:10]],
            "requests": sum(row[2] for row in results) + sum(row["requests"] for row in textbooks),
            "provider": "Publisher indexes",
            **({"textbooks": textbooks} if textbooks else {}),
            **({"error": "publisher_indexes_unavailable"}
               if not any(row[1] for row in results) and not any("entries" in row for row in textbooks) else {})}


class Catalogue(HTMLParser):
    def __init__(self):
        super().__init__()
        self.link = None
        self.label = []
        self.entries = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.link = dict(attrs).get("href")
            self.label = []

    def handle_data(self, text):
        if self.link:
            self.label.append(text)

    def handle_endtag(self, tag):
        if tag == "a" and self.link:
            self.entries.append((self.link, " ".join(" ".join(self.label).split())))
            self.link = None


def publisher_native(query):
    """Query configured publisher catalogues and search APIs; return leads, not evidence."""
    hosts = json.loads(os.environ.get("DAILY_PUBLISHERS", "{}"))
    config = json.loads(os.getenv("BRIEFGEN_NATIVE_PUBLISHERS", "{}"))
    catalogues = [(url, "catalogue") for url in config.get("catalogues", [])[:8]]
    searches = [(f"https://{host}/wp-json/wp/v2/search?" + urlencode({"search": query, "per_page": 6}),
                 "wordpress") for host in config.get("wordpress", [])[:8] if host in hosts]

    def terms(text):
        common = {"effect", "example", "explain", "how", "interpretation", "what", "which", "from", "with",
                  "information", "beginning", "mechanic", "verified", "read"}
        return {word.removesuffix("s") for word in re.findall(r"[a-z]{3,}", text.casefold())
                if word.removesuffix("s") not in common}

    query_words = terms(query)

    def lookup(entry):
        url, kind = entry
        mime = "text/html" if kind == "catalogue" else "application/json"
        result = download(url, limit=1024*1024, types={mime}, permitted=hosts)
        if "error" in result:
            return [], result["requests"], {"endpoint": url, "error": result["error"]}
        text = result["data"].decode(result["charset"], errors="replace")
        if kind == "catalogue":
            page = Catalogue()
            page.feed(text)
            candidates = []
            for href, label in page.entries:
                candidate = urljoin(url, href).split("#")[0]
                parsed = urlsplit(candidate)
                if candidate == url or parsed.hostname != urlsplit(url).hostname:
                    continue
                words = terms(label + " " + parsed.path.rsplit("/", 1)[-1])
                if label and (hits := query_words & words):
                    candidates.append((len(hits)**2 / (1 + len(words)), candidate, label))
            leads = [{"url": page_url, "title": label} for _, page_url, label in sorted(
                set(candidates), reverse=True)[:4]]
        else:
            try:
                leads = [{"url": row["url"], "title": unescape(row["title"])} for row in json.loads(text)]
            except (KeyError, TypeError, ValueError):
                return [], result["requests"], {"endpoint": url, "error": "invalid_search_response"}
        leads = [row for row in leads if (parsed := urlsplit(row["url"])).scheme == "https"
                 and parsed.netloc == parsed.hostname and parsed.hostname in hosts]
        return leads, result["requests"], {"endpoint": url, "leads": len(leads)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lookup, catalogues + searches))
    unique = {row["url"]: row for leads, _, _ in results for row in leads}
    events = [receipt for _, _, receipt in results]
    return {"pages": list(unique.values()), "requests": sum(calls for _, calls, _ in results),
            "provider": "Publisher catalogues and APIs", "endpoints": events,
            **({"error": "unavailable"} if not any("leads" in r for r in events) else {})}


def main():
    from pathlib import Path
    action, argument = sys.argv[1:3]
    if action == "document":
        result = fetch(argument, Path(sys.argv[3]))
    else:
        result = {"wikimedia": wikimedia, "crossref": crossref, "brave": brave,
                   "publisher-index": publisher_index, "publisher-native": publisher_native}[action](argument)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
