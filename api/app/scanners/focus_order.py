from playwright.sync_api import sync_playwright

from app.crawler.crawler import CrawlStatus
from app.scanners.keyboard import NAV_TIMEOUT_MS, tab_walk
from app.schemas import Finding

SOURCE = "focus_order_test"
CHECK_ID = "focus_order"

ROW_TOLERANCE = 12
MAX_ISSUES_SHOWN = 5
MAX_SELECTOR_LEN = 120


def _short(selector):
    return selector if len(selector) <= MAX_SELECTOR_LEN else selector[:MAX_SELECTOR_LEN] + "..."


def _finding(status, evidence):
    return Finding(check_id=CHECK_ID, source=SOURCE, status=status, evidence=evidence)


def _ordered_steps(steps):
    ordered = []
    seen = set()
    for step in steps:
        if step is None or step["selector"] in seen:
            break
        seen.add(step["selector"])
        ordered.append(step)
    return ordered


def _is_rtl(page):
    return page.evaluate("() => getComputedStyle(document.documentElement).direction") == "rtl"


def _check_page(page, url):
    prefix = f"[{url}] "
    steps, n = tab_walk(page, "forward")
    if n < 2:
        return _finding("not-applicable", "")

    ordered = _ordered_steps(steps)
    if len(ordered) < 2:
        return _finding("not-checked", prefix + "Not enough focusable elements reached to compare order")

    rtl = _is_rtl(page)
    dom_issues = []
    visual_issues = []

    for a, b in zip(ordered, ordered[1:]):
        a_sel, b_sel = _short(a["selector"]), _short(b["selector"])

        if b["dom_index"] < a["dom_index"]:
            dom_issues.append(
                prefix + f"Tab order jumps from {a_sel} to {b_sel}, which comes earlier in the DOM "
                f"(tabindex {a['tabindex']}/{b['tabindex']})"
            )

        if a["fixed"] or b["fixed"]:
            continue

        ay, by = a["rect"]["y"], b["rect"]["y"]
        ax, bx = a["rect"]["x"], b["rect"]["x"]

        if by < ay - ROW_TOLERANCE:
            visual_issues.append(prefix + f"Focus moves up from {a_sel} to {b_sel}")
        elif abs(by - ay) <= ROW_TOLERANCE:
            behind = bx > ax + ROW_TOLERANCE if rtl else bx < ax - ROW_TOLERANCE
            if behind:
                visual_issues.append(prefix + f"Focus moves backward within a row from {a_sel} to {b_sel}")

    issues = dom_issues + visual_issues
    if issues:
        return _finding("needs-review", "\n".join(issues[:MAX_ISSUES_SHOWN]))
    return _finding("pass", "")


def _run_one(browser, snap):
    prefix = f"[{snap.url}] "
    page = None
    try:
        page = browser.new_page()
        page.goto(snap.url, wait_until="load", timeout=NAV_TIMEOUT_MS)
        return _check_page(page, snap.url)
    except Exception:
        return _finding("not-checked", prefix + "Page could not be tested (load error or timeout)")
    finally:
        if page is not None:
            try:
                page.close()
            except Exception:
                pass


def _is_failed(snap):
    return snap.status == CrawlStatus.CRAWL_FAILED


def run_focus_order_test(snapshots):
    testable = [s for s in snapshots if not _is_failed(s)]
    if not testable:
        return []
    findings = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for snap in testable:
                    findings.append(_run_one(browser, snap))
            finally:
                browser.close()
    except Exception:
        for snap in testable[len(findings):]:
            findings.append(_finding(
                "not-checked", f"[{snap.url}] Browser could not be started"))
    return findings