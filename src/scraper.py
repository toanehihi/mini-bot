import re
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify

from config import ARTICLES_API, OUT

# Fetch articles page by page, starting from ARTICLES_API.
# Each request uses a 30-second timeout and raises an exception for HTTP errors.
# Parse the JSON response and yield each article individually (not a full list),
# so the caller can process articles without loading every page into memory.
# Follow next_page until it is null, which marks the end of pagination.
def fetch_articles():
    url = ARTICLES_API
    while url:
        res = requests.get(url, timeout=30)
        res.raise_for_status()
        data = res.json()
        yield from data["articles"]
        url = data["next_page"]


def slugify(html_url):
    last = unquote(html_url.rstrip("/").split("/")[-1])
    return re.sub(r"[^a-z0-9]+", "-", last.lower()).strip("-")


def to_markdown(article):
    soup = BeautifulSoup(article["body"], "html.parser")
    for tag in soup(["script", "style", "nav"]):
        tag.decompose()
    for frame in soup("iframe"):  # keep video links instead of embedding them
        link = soup.new_tag("a", href=frame.get("src", ""))
        link.string = "Video"
        frame.replace_with(link)
    for br in soup.select("pre br"):  # replace <br> in <pre> with newlines
        br.replace_with("\n")
    body = markdownify(str(soup), heading_style="ATX").strip()
    return f"# {article['title']}\n\nArticle URL: {article['html_url']}\n\n{body}\n"


def scrape():
    OUT.mkdir(exist_ok=True)
    count = 0
    for article in fetch_articles():
        if article["draft"] or not article["body"]:
            continue
        path = OUT / f"{slugify(article['html_url'])}.md"
        path.write_text(to_markdown(article), encoding="utf-8")
        count += 1
    print(f"Saved {count} articles to {OUT}/")


if __name__ == "__main__":
    scrape()