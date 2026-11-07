import csv
import re
import time
from pathlib import Path

from app.crawler.crawler import CrawlStatus, crawl

REPO_ROOT = Path(__file__).resolve().parent.parent
SITES_FILE = REPO_ROOT / "docs" / "crawler" / "crawler_sites.md"
RESULTS_FILE = REPO_ROOT / "docs" / "crawler" / "results_test1.csv"

# Words that show the page is a block page, not the real site
BLOCK_WORDS = [
    "just a moment",
    "verify you are human",
    "vérifiez que vous êtes",
    "access denied",
    "cloudflare",
]


def read_urls():
    text = SITES_FILE.read_text(encoding="utf-8")
    return re.findall(r"\|\s*\d+\s*\|\s*(https?://\S+?)\s*\|", text)


def main():
    urls = read_urls()
    print(f"{len(urls)} sites to test")
    rows = []

    for number, url in enumerate(urls, start=1):
        print(f"[{number}/{len(urls)}] {url} ...", flush=True)
        try:
            snaps = crawl(url)
                # We want to record any crash and go on with the next site
        except Exception as e:  # noqa: BLE001 # the crawler itself crashed
            rows.append([number, url, "fails", 0, 0, "", f"CRASH: {e!r}"[:200], ""])
            print("   -> CRASH")
            continue

        home = snaps[0]
        pages_ok = sum(s.status == CrawlStatus.SUCCESS for s in snaps)

        if home.status != CrawlStatus.SUCCESS:
            result = "fails"
        elif pages_ok == len(snaps):
            result = "works"
        else:
            result = "partial"

        # A SUCCESS can still be a fake result (block page, empty page)
        note = ""
        if home.status == CrawlStatus.SUCCESS:
            dom = home.dom.lower()
            if len(dom) < 500 or any(word in dom for word in BLOCK_WORDS):
                note = "CHECK MANUALLY: possible block page or empty page"

        rows.append(
            [
                number,
                url,
                result,
                pages_ok,
                len(snaps),
                home.load_time_ms,
                (home.error or "")[:200],
                note,
            ]
        )
        print(f"   -> {result} ({pages_ok}/{len(snaps)} pages) {note}")
        time.sleep(2)  # be polite with the servers

    with open(RESULTS_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["#", "url", "result", "pages_ok", "pages_total", "home_ms", "error", "note"]
        )
        writer.writerows(rows)
    print(f"Done. Results saved in {RESULTS_FILE}")


if __name__ == "__main__":
    main()
