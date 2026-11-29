#!/usr/bin/env python3
"""Opt-in publisher broker. Exact allowlisted hosts, no redirects or ambient proxies."""
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
import os
from socket import timeout
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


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


def download(url, *, limit, types, permitted):
    parsed = urlsplit(url)
    agent = os.getenv("DAILY_HTTP_AGENT")
    if (parsed.scheme != "https" or parsed.netloc != parsed.hostname or parsed.hostname not in permitted
            or not agent):
        return {"error": "publisher_not_configured", "requests": 0}
    opener = build_opener(ProxyHandler({}), NoRedirects())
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
    response = download(url, limit=1024*1024, types={"text/plain", "text/html"}, permitted=hosts)
    if "error" in response:
        return response
    data = response.pop("data")
    text = data.decode(response.pop("charset"), errors="replace")
    links = []
    if response.pop("mime") == "text/html":
        parser = PublisherPage()
        parser.feed(text)
        text = "\n".join(parser.chunks)
        links = list(dict.fromkeys(urljoin(url, link).split("#")[0] for link in parser.links))
        links = [link for link in links if urlsplit(link).hostname in hosts and link != url][:20]
    sha = hashlib.sha256(data).hexdigest()
    (store / f"{sha}.raw").write_bytes(data)
    return {**response, "text": text, "links": links, "publisher": hosts[urlsplit(url).hostname],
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


def main():
    from pathlib import Path
    action, argument = sys.argv[1:3]
    if action == "document":
        result = fetch(argument, Path(sys.argv[3]))
    else:
        result = {"wikimedia": wikimedia, "crossref": crossref, "brave": brave}[action](argument)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
