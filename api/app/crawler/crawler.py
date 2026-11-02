# Web crawler implementation using Playwright (Phase 2).

from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse, urldefrag
from pathlib import Path
from playwright.sync_api import sync_playwright
import time
from enum import Enum


class CrawlStatus(Enum):
    SUCCESS = "success"
    CRAWL_FAILED = "CrawlFailed"
@dataclass
class PageSnapshot:
    url:str
    dom:str
    screenshot_path:str
    a11y_tree:list
    load_time_ms:float
    status: CrawlStatus
    final_url: str
    error:Optional[str]=None



#fonction qui attend le rendu js
def wait_for_rendering(page):
    try:
        page.wait_for_load_state("networkidle",timeout=5000)
    except Exception:
        pass
    page.wait_for_timeout(500) #timeput lil timeout


def extract_internal_links(page, base_url):
    links=page.locator("a[href]").evaluate_all("(elements) => elements.map(a => a.href)")
    base_domain=urlparse(base_url).hostname
    internal_links=[]

    for link in links:
        link= urldefrag(link).url # retirer les fragments
        parsed_link= urlparse(link)
        if parsed_link.scheme not in ("http", "https"):
            continue
        if parsed_link.hostname == base_domain: # que les liens internes
            if link not in internal_links:
                internal_links.append(link)
    return internal_links


def capture_page(page, url, index):

    start = time.perf_counter()
    try:
        page.goto(url,wait_until="domcontentloaded",timeout=30000)

        wait_for_rendering(page)
        response_time = (time.perf_counter()-start) * 1000
        dom = page.content()
        title = page.title()

        site_name = urlparse(url).hostname.replace(".", "_")
        SCREENSHOTS_DIR = Path(__file__).resolve().parent / "screenshots" / site_name
        SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
        screenshot_path = SCREENSHOTS_DIR / f"page_{index}.png"
        page.screenshot(path=screenshot_path,full_page=True)

        session= page.context.new_cdp_session(page)

        try:
            result = session.send( "Accessibility.getFullAXTree")
            accessibility_tree = result.get("nodes", [])
        finally:
            session.detach()

        return PageSnapshot(
            url=url,
            dom=dom,
            screenshot_path=screenshot_path,
            a11y_tree=accessibility_tree,
            load_time_ms=round(response_time, 2),
            status=CrawlStatus.SUCCESS,
            final_url=page.url)

    except Exception as e:

        return PageSnapshot(
            url=url,
            dom="",
            screenshot_path="",
            a11y_tree=[],
            load_time_ms=round((time.perf_counter() - start) * 1000, 2),
            status=CrawlStatus.CRAWL_FAILED,
            final_url = page.url,
        error=str(e))


def crawl(url, max_internal_links=5):

    snapshots = []
    with sync_playwright() as playwright:

        browser = playwright.chromium.launch(headless=True)
        page= browser.new_page()
        homepage = capture_page(page, url, 0)
        snapshots.append(homepage)

        if homepage.error is not None:
            browser.close()
            return snapshots

        links= extract_internal_links(page,homepage.final_url)
        selected_links = links[:max_internal_links]
        for index, link in enumerate(selected_links, start=1):
            snapshot = capture_page(page,link,index)
            snapshots.append(snapshot)

        browser.close()
    return snapshots
