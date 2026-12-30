"""Read-only checks for the public Sahil Lab sites. Standard library only."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from xml.etree import ElementTree
from pathlib import Path
import sys


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonical = []
        self.title = False
        self.description = False
        self.blocked = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        name = (a.get("name") or "").lower()
        value = (a.get("content") or "").strip()
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical.append(a.get("href"))
        if tag == "title":
            self.title = True
        if tag == "meta" and name == "description" and value:
            self.description = True
        if tag == "meta" and name in ("robots", "googlebot", "bingbot"):
            self.blocked |= "noindex" in value.lower() or value.lower() == "none"


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": "SahilLab-SiteCheck/1.0"}), timeout=15) as response:
        data = response.read(5_000_001)
        if len(data) > 5_000_000:
            raise ValueError("response exceeds check limit")
        return data.decode("utf-8-sig"), response.headers.get("X-Robots-Tag", "").lower()


def check(url):
    try:
        root = url.removesuffix("sitemap.xml")
        origin = "https://" + urlsplit(url).netloc
        robots, _ = fetch(origin + "/robots.txt")
        if "Sitemap: " + url not in robots.splitlines():
            raise ValueError("missing sitemap declaration in robots.txt")
        xml, _ = fetch(url)
        entries = [e.text for e in ElementTree.fromstring(xml).findall("{*}url/{*}loc")]
        if not entries or len(entries) != len(set(entries)) or any(
                not entry or not entry.startswith(root) or "#" in entry for entry in entries):
            raise ValueError("empty, duplicate, fragment or out-of-scope sitemap URL")
        if root not in entries:
            raise ValueError("homepage absent from sitemap")
        page, directives = fetch(root)
        head = Head()
        head.feed(page.split("</head>", 1)[0])
        if head.blocked or "noindex" in directives or directives == "none":
            raise ValueError("homepage marked noindex")
        if head.canonical != [root] or not head.title or not head.description:
            raise ValueError("check homepage canonical, title and description")
        print(root, len(entries), "URLs")
        return True
    except Exception as exc:
        print(url, str(exc), file=sys.stderr)
        return False


if __name__ == "__main__":
    robots = Path(__file__).resolve().parents[1] / "docs" / "robots.txt"
    targets = [line.split()[1] for line in robots.read_text().splitlines()
               if line.startswith("Sitemap: https://sahillab.com/")]
    targets.extend(f"https://{sub}.sahillab.com/sitemap.xml"
                   for sub in ("studio", "sustainability", "learn"))
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(check, targets))
    sys.exit(0 if len(results) == 14 and all(results) else 1)
