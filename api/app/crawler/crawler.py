# Web crawler implementation using Playwright (Phase 2).

import ipaddress
import socket
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from urllib.parse import urldefrag, urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


class CrawlStatus(Enum):
    SUCCESS = "success"
    CRAWL_FAILED = "CrawlFailed"


@dataclass
class PageSnapshot:
    url: str
    dom: str
    screenshot_path: str
    a11y_tree: list
    load_time_ms: float
    status: CrawlStatus
    final_url: str
    nav_structure: list = field(default_factory=list)
    error: str | None = None


NON_HTML_EXTENSIONS = {
    ".pdf",
    ".zip",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".docx",
    ".doc",
    ".xlsx",
    ".xls",
    ".pptx",
    ".ppt",
    ".mp4",
    ".mp3",
    ".wav",
    ".avi",
    ".mov",
    ".mkv",
    ".webm",
    ".tar",
    ".gz",
    ".7z",
    ".rar",
    ".exe",
    ".dmg",
    ".iso",
    ".csv",
}


# fonction qui attend le rendu js
def wait_for_rendering(page):
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except PlaywrightTimeoutError:
        pass
    page.wait_for_timeout(500)  # timeput for timeout


DEFAULT_SCREENSHOTS_DIR = Path("output/screenshots")


def extract_internal_links(page, base_url):
    links = page.locator("a[href]").evaluate_all("(elements) => elements.map(a => a.href)")
    try:
        base_domain = urlparse(base_url).hostname
    except ValueError:
        return []
    if not base_domain:
        return []
    internal_links = []

    for link in links:
        link = urldefrag(link).url  # retirer les fragments
        try:
            parsed_link = urlparse(link)
        except ValueError:
            continue
        if parsed_link.scheme not in ("http", "https") or not parsed_link.hostname:
            continue
        if Path(parsed_link.path).suffix.lower() in NON_HTML_EXTENSIONS:
            continue
        if (
            parsed_link.hostname == base_domain and link not in internal_links
        ):  # que les liens internes
            internal_links.append(link)
    return internal_links

def extract_navigation(page):

    navigation = page.evaluate("""
        () => {

            const navElements = Array.from(
                document.querySelectorAll("nav, [role='navigation']")
            );

            function isNavigationElement(element) {
                return (
                    element.tagName.toLowerCase() === "nav" ||
                    element.getAttribute("role") === "navigation"
                );
            }

            function normalizeText(text) {
                return (text || "").replace(/\\s+/g, " ").trim();
            }

            function buildTree(element, rootNavigation) {

                const tag = element.tagName.toLowerCase();
                if (["script", "style", "svg"].includes(tag)) {
                    return null;
                }
                const text = normalizeText(element.innerText);
                const imageAlt = Array.from(element.querySelectorAll("img"))
                    .map(img => normalizeText(img.getAttribute("alt")))
                    .filter(Boolean)
                    .join(" ");

                const label =
                    element.getAttribute("aria-label") ||
                    element.getAttribute("title") ||
                    imageAlt ||
                    null;

                const isInteractive =
                    tag === "a" ||
                    tag === "button" ||
                    element.getAttribute("role") === "link" ||
                    element.getAttribute("role") === "button";

                let href = null;

                const rawHref = element.getAttribute("href");
                if (tag === "a" && rawHref !== null) {
                    if (!rawHref.trim()) {
                        return null;
                    }
                    try {
                        const url = new URL(rawHref, document.baseURI);
                        if (!["http:", "https:", "file:"].includes(url.protocol)) {
                            return null;
                        }
                        url.hash = "";
                        href = url.href;
                    } catch {
                        return null;
                    }
                }

                return {
                    tag: tag,
                    role: element.getAttribute("role"),
                    ariaLabel: element.getAttribute("aria-label"),
                    label: label,
                    text: isInteractive
                        ? (text || label || "")
                        : "",
                    href: href,
                    ariaCurrent: element.getAttribute("aria-current"),
                    ariaExpanded: element.getAttribute("aria-expanded"),
                    children: Array.from(element.children)
                        .map(child => {
                            if (child !== rootNavigation && isNavigationElement(child)) {
                                return null;
                            }
                            return buildTree(child, rootNavigation);
                        })
                        .filter(Boolean)
                };
            }
            return navElements.map(nav => buildTree(nav, nav));
        }
    """)
    return navigation

def _blocked_snapshot(url, start):
    return PageSnapshot(
        url=url,
        dom="",
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=round((time.perf_counter() - start) * 1000, 2),
        status=CrawlStatus.CRAWL_FAILED,
        final_url=url,
        error="blocked: private or internal address",
    )


def _chain_is_public(page, response):
    urls = [page.url]
    request = response.request if response is not None else None
    while request is not None:
        urls.append(request.url)
        request = request.redirected_from
    return all(is_public_url(u) for u in urls)


def capture_page(page, url, index, screenshots_dir=None):
    start = time.perf_counter()
    try:
        try:
            parsed_url = urlparse(url)
        except ValueError as e:
            return PageSnapshot(
                url=url,
                dom="",
                screenshot_path="",
                a11y_tree=[],
                load_time_ms=round((time.perf_counter() - start) * 1000, 2),
                status=CrawlStatus.CRAWL_FAILED,
                final_url=url,
                nav_structure=[],
                error=f"Malformed URL: {e}",
            )
        if parsed_url.scheme not in ("http", "https") or not parsed_url.hostname:
            return PageSnapshot(
                url=url,
                dom="",
                screenshot_path="",
                a11y_tree=[],
                load_time_ms=round((time.perf_counter() - start) * 1000, 2),
                status=CrawlStatus.CRAWL_FAILED,
                final_url=url,
                nav_structure=[],
                error="Only http and https schemes with valid hostnames are supported",
            )

        if not is_public_url(url):
            return PageSnapshot(
                url=url,
                dom="",
                screenshot_path="",
                a11y_tree=[],
                load_time_ms=round((time.perf_counter() - start) * 1000, 2),
                status=CrawlStatus.CRAWL_FAILED,
                final_url=url,
                error="blocked: private or internal address",
            )
        response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
        if not _chain_is_public(page, response):
            return _blocked_snapshot(url, start)
        if response is not None and response.status >= 400:
            error = (
                "HTTP 403: the target site denied the crawler request"
                if response.status == 403
                else f"HTTP {response.status}"
            )
            return PageSnapshot(
                url=url,
                dom="",
                screenshot_path="",
                a11y_tree=[],
                load_time_ms=round((time.perf_counter() - start) * 1000, 2),
                status=CrawlStatus.CRAWL_FAILED,
                final_url=page.url,
                nav_structure=[],
                error=error,
            )
        wait_for_rendering(page)
        if not is_public_url(page.url):
            return _blocked_snapshot(url, start)
        response_time = (time.perf_counter() - start) * 1000
        dom = page.content()
        nav_structure = extract_navigation(page)
        site_name = (parsed_url.hostname or "unknown").replace(".", "_")
        base_screenshots_dir = (
            Path(screenshots_dir) if screenshots_dir is not None else DEFAULT_SCREENSHOTS_DIR
        )
        screenshots_folder = base_screenshots_dir / site_name
        screenshots_folder.mkdir(parents=True, exist_ok=True)
        screenshot_file = screenshots_folder / f"page_{index}.png"
        page.screenshot(path=str(screenshot_file), full_page=True)

        session = page.context.new_cdp_session(page)

        try:
            result = session.send("Accessibility.getFullAXTree")
            accessibility_tree = result.get("nodes", [])
        finally:
            session.detach()

        return PageSnapshot(
            url=url,
            dom=dom,
            screenshot_path=str(screenshot_file),
            a11y_tree=accessibility_tree,
            load_time_ms=round(response_time, 2),
            status=CrawlStatus.SUCCESS,
            final_url=page.url,
            nav_structure=nav_structure,
        )

    except PlaywrightError as e:
        return PageSnapshot(
            url=url,
            dom="",
            screenshot_path="",
            a11y_tree=[],
            load_time_ms=round((time.perf_counter() - start) * 1000, 2),
            status=CrawlStatus.CRAWL_FAILED,
            final_url=page.url,
            nav_structure=[],
            error=str(e),
        )


def crawl(
    url: str,
    max_internal_links: int = 5,
    screenshots_dir: str | Path | None = None,
    browser=None,
) -> list[PageSnapshot]:
    """Crawl a website starting at the given homepage URL and follow internal links.

    Args:
        url: The root/homepage URL to start crawling from.
        max_internal_links: Maximum number of internal links to successfully crawl
            in addition to the homepage. Defaults to 5.
        screenshots_dir: Output directory where screenshots are saved.
            Defaults to DEFAULT_SCREENSHOTS_DIR (output/screenshots).
        browser: An optional Playwright Browser instance to reuse.
            When provided, the caller is responsible for its lifecycle.
            When omitted, a new Chromium browser is launched and closed automatically.

    Returns:
        list[PageSnapshot]: A list of captured page snapshots.
            - When the homepage fails (e.g. connection refused, unknown host,
              HTTP status >= 400, or invalid/non-HTTP scheme):
              Returns a single-element list containing the homepage snapshot with
              status=CrawlStatus.CRAWL_FAILED, error set to the failure message,
              dom="", screenshot_path="", and a11y_tree=[]. No internal links are crawled.
            - When an inner page fails (e.g. HTTP status >= 400 or network error):
              The failed inner page is recorded in the returned list as a snapshot with
              status=CrawlStatus.CRAWL_FAILED and error set to the failure message.
              It is skipped from full scanning (dom="", screenshot_path="", a11y_tree=[])
              and does NOT count toward the max_internal_links quota of successfully
              scanned pages. The crawler continues scanning subsequent internal links.
    """
    snapshots = []
    own_browser = browser is None
    pw_context = None

    if own_browser:
        pw_context = sync_playwright().start()
        browser = pw_context.chromium.launch(headless=True)

    try:
        context = browser.new_context()
        context.route("**/*", block_private_requests)
        page = context.new_page()
        homepage = capture_page(page, url, 0, screenshots_dir=screenshots_dir)
        snapshots.append(homepage)

        if homepage.status == CrawlStatus.CRAWL_FAILED or homepage.error is not None:
            context.close()
            return snapshots

        links = extract_internal_links(page, homepage.final_url)
        successful_count = 0
        for link in links:
            if successful_count >= max_internal_links:
                break
            snapshot = capture_page(page, link, len(snapshots), screenshots_dir=screenshots_dir)
            snapshots.append(snapshot)
            if snapshot.status == CrawlStatus.SUCCESS:
                successful_count += 1

        context.close()
    finally:
        if own_browser:
            browser.close()
            if pw_context:
                pw_context.stop()
    return snapshots


# partie de sécurité pour bloquer les adresses IP locales et privées


def is_public_url(url):
    """Return True only if the URL is http(s) and ALL its IP addresses are public."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or not host:
        return False  # blocks file://, ftp://, about:, etc.
    try:
        infos = socket.getaddrinfo(host, None)
    except (OSError, UnicodeError):
        return False  # cannot resolve: refuse
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            return False
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped  # ::ffff:127.0.0.1 becomes 127.0.0.1
        if not ip.is_global or ip.is_multicast:
            return False
    return True


def block_private_requests(route):
    """Check EVERY browser request (redirects, images, scripts, iframes)."""
    url = route.request.url
    if url.startswith(("data:", "blob:")) or is_public_url(url):
        route.continue_()
    else:
        route.abort()
