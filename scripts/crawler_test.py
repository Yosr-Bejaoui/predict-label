from app.crawler import CrawlStatus, crawl

SITES = {
    "https://example.com": "statique simple",
    "https://en.wikipedia.org": "statique gros",
    "https://news.ycombinator.com": "statique simple",
    "https://react.dev": "JS / SPA",
    "https://angular.dev": "JS / SPA",
    "https://x.com": "SPA + bloque les bots",
    "https://httpbin.org/delay/25": "très lent (timeout attendu)",
    "https://www.linkedin.com": "bloque les bots",
    "https://www.amazon.com": "bloque les bots",
    "https://www.tunisie.gov.tn": "site gouvernemental local",
}


def main():
    for url, description in SITES.items():
        print("\n SITE :", url)
        print("TYPE :", description)

        pages = crawl(url, max_internal_links=5)
        for page in pages:
            print("URL :", page.url)
            print("Status :", page.status.value)
            print("Load time :", page.load_time_ms, "ms")
            print("Screenshot :", page.screenshot_path)
            print("DOM length :", len(page.dom))
            print("Accessibility nodes :", len(page.a11y_tree))
            print("Error :", page.error)

            if page.status == CrawlStatus.CRAWL_FAILED:
                print("RESULT : CRAWL FAILED")
            else:
                print("RESULT : SUCCESS")


if __name__ == "__main__":
    main()
