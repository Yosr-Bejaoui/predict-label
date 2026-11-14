import argparse
import json
import sys

from app.crawler.crawler import CrawlStatus, crawl


def main() -> int:
    parser = argparse.ArgumentParser(description="Crawl one URL and print a JSON summary.")
    parser.add_argument("url")
    args = parser.parse_args()

    snapshots = crawl(args.url)
    errors = [
        {"url": snapshot.url, "error": snapshot.error}
        for snapshot in snapshots
        if snapshot.status == CrawlStatus.CRAWL_FAILED
    ]
    summary = {
        "page_count": len(snapshots),
        "final_url": snapshots[-1].final_url if snapshots else args.url,
        "errors": errors,
    }
    print(json.dumps(summary))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
