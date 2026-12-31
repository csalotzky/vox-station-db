"""Read DAB service IDs published on the Arcom station pages."""

from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import json
import re
from threading import Lock
from time import monotonic, sleep
from urllib.parse import urljoin, urlsplit

from ..snapshots import download


INDEX = "https://www.arcom.fr/radio-et-audio-numerique/radio-fm-dab/radios"
SID = re.compile(r"\bDAB\+\s*[-–]\s*[^;<>]*?\s*[-–]\s*SID\s*=\s*([0-9A-F]{4})\b", re.I)


class StationPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()
        self.headings = []
        self.items = []
        self.heading = None
        self.item = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                url = urlsplit(urljoin(INDEX + "/", href))
                prefix = urlsplit(INDEX).path + "/"
                if url.netloc == "www.arcom.fr" and url.path.startswith(prefix) and "/" not in url.path[len(prefix):].strip("/"):
                    self.links.add(url._replace(query="", fragment="").geturl())
        elif tag == "h1":
            self.heading = []
        elif tag == "li":
            self.item = []

    def handle_endtag(self, tag):
        if tag == "h1" and self.heading is not None:
            self.headings.append(" ".join(" ".join(self.heading).split()))
            self.heading = None
        elif tag == "li" and self.item is not None:
            self.items.append(" ".join(" ".join(self.item).split()))
            self.item = None

    def handle_data(self, data):
        if self.heading is not None:
            self.heading.append(data)
        if self.item is not None:
            self.item.append(data)


def station_sid(source):
    page = StationPage()
    page.feed(source["content"])
    matches = {match[1].upper() for item in page.items for match in SID.finditer(item)}
    if len(matches) != 1 or len(page.headings) != 1:
        return None
    sid = matches.pop()
    return {"sid": sid, "name": page.headings[0], "url": source["url"],
            "retrieved_on": source["retrieved_on"]}


def fetch_arcom_dab(index=None, cached=None):
    index = index or download(INDEX)
    page = StationPage()
    page.feed(index["content"])
    if not page.links:
        raise ValueError("No Arcom station links found")
    results = dict(cached or {})
    lock = Lock()
    next_start = 0

    def inspect(url):
        nonlocal next_start
        for attempt in range(2):
            try:
                with lock:
                    sleep(max(0, next_start - monotonic()))
                    next_start = monotonic() + 0.4
                return station_sid(download(url))
            except OSError:
                if attempt:
                    raise
                sleep(2)

    failures = []
    remaining = sorted(page.links - results.keys())
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {url: pool.submit(inspect, url) for url in remaining}
        for index_number, (url, future) in enumerate(futures.items(), 1):
            try:
                results[url] = future.result()
            except OSError:
                failures.append(url)
            if index_number % 100 == 0:
                print(f"Arcom: checked {index_number} of {len(remaining)} pages", flush=True)
    records = [results[url] for url in sorted(page.links & results.keys()) if results[url]]
    if not records:
        raise ValueError("No unambiguous DAB service IDs found in Arcom")
    return {"url": index["url"], "retrieved_on": index["retrieved_on"],
            "content": json.dumps({"checked": len(page.links) - len(failures), "failed": failures,
                                   "records": records}, ensure_ascii=False)}
