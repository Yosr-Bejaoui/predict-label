from playwright.sync_api import sync_playwright

from app.crawler.crawler import CrawlStatus
from app.schemas import Finding

SOURCE = "keyboard_test"
CHECK_ID = "keyboard_trap"

NAV_TIMEOUT_MS = 15_000
KEY_DELAY_MS = 30
STEP_MARGIN = 10
WRAP_COVERAGE = 0.6
STUCK_STREAK = 3
MAX_SELECTOR_LEN = 120
FRAME_TAGS = ("iframe", "frame")

WALKS = (
    ("forward", "Tab"),
    ("backward", "Shift+Tab"),
)

COUNT_JS = r"""
() => [...document.querySelectorAll(
    'a[href], button, input:not([type=hidden]), select, textarea, summary, [tabindex], [contenteditable=true]'
  )].filter(el =>
    !el.disabled &&
    el.tabIndex >= 0 &&
    el.getClientRects().length > 0 &&
    getComputedStyle(el).visibility !== 'hidden'
  ).length
"""

DESCRIBE_JS = r"""
() => {
  const el = document.activeElement;
  if (!el || el === document.body || el === document.documentElement) return null;
  const r = el.getBoundingClientRect();
  const cs = getComputedStyle(el);
  const path = [];
  let n = el;
  while (n && n.nodeType === 1 && n !== document.body) {
    let s = n.tagName.toLowerCase();
    if (n.id) { path.unshift(s + '#' + n.id); break; }
    const sib = [...n.parentNode.children].filter(c => c.tagName === n.tagName);
    if (sib.length > 1) s += ':nth-of-type(' + (sib.indexOf(n) + 1) + ')';
    path.unshift(s);
    n = n.parentNode;
  }
  return {
    selector: path.join(' > '),
    tag: el.tagName.toLowerCase(),
    text: (el.getAttribute('aria-label') || el.innerText || el.value || '').trim().slice(0, 60),
    tabindex: el.getAttribute('tabindex'),
    dom_index: [...document.getElementsByTagName('*')].indexOf(el),
    fixed: cs.position === 'fixed' || cs.position === 'sticky',
    rect: { x: r.x, y: r.y + window.scrollY, w: r.width, h: r.height },
  };
}
"""


def count_focusable(page):
    return page.evaluate(COUNT_JS)


def blur_active_element(page):
    page.evaluate("() => { if (document.activeElement) document.activeElement.blur(); }")


def scroll_to_top(page):
    page.evaluate("() => window.scrollTo(0, 0)")


def tab_walk(page, direction="forward", max_steps=None):
    n = count_focusable(page)
    if max_steps is None:
        max_steps = n + STEP_MARGIN
    blur_active_element(page)
    scroll_to_top(page)
    key = "Tab" if direction == "forward" else "Shift+Tab"
    steps = []
    for _ in range(max_steps):
        page.keyboard.press(key)
        page.wait_for_timeout(KEY_DELAY_MS)
        step = page.evaluate(DESCRIBE_JS)
        steps.append(step)
        if step is None:
            break
    return steps, n


def _short(selector):
    return selector if len(selector) <= MAX_SELECTOR_LEN else selector[:MAX_SELECTOR_LEN] + "..."


def _analyze(steps, n):
    seen = []
    streak = 1
    for i, step in enumerate(steps):
        if step is None:
            return {"outcome": "exited", "visited": len(seen)}
        key = step["selector"]
        if seen and key == seen[-1]:
            streak += 1
            if streak >= STUCK_STREAK and n > 1:
                return {"outcome": "stuck", "presses": i + 1, "selector": key,
                        "cycle": seen[:]}
            continue
        streak = 1
        if seen and key == seen[0]:
            if len(seen) < WRAP_COVERAGE * n:
                return {"outcome": "short_cycle", "visited": len(seen), "expected": n,
                        "selector": seen[-1], "presses": i + 1, "cycle": seen[:]}
            return {"outcome": "wrapped", "visited": len(seen)}
        if key in seen:
            return {"outcome": "loop", "presses": i + 1, "selector": key,
                    "cycle": seen[:]}
        seen.append(key)
    if n <= 1:
        return {"outcome": "wrapped", "visited": len(seen)}
    return {"outcome": "exhausted", "visited": len(seen)}


def _escape_frees(page, cycle):
    page.keyboard.press("Escape")
    for _ in range(len(cycle) + 1):
        page.keyboard.press("Tab")
        page.wait_for_timeout(KEY_DELAY_MS)
        after = page.evaluate(DESCRIBE_JS)
        if after is None or after["selector"] not in cycle:
            return True
    return False


def _finding(status, evidence):
    return Finding(check_id=CHECK_ID, source=SOURCE, status=status, evidence=evidence)


def _check_page(page, url):
    prefix = f"[{url}] "
    lines = []
    worst = "pass"

    for direction, label in WALKS:
        steps, n = tab_walk(page, direction)
        if n == 0:
            return _finding("not-checked", prefix + "No focusable elements to test")

        res = _analyze(steps, n)
        outcome = res["outcome"]

        if outcome in ("stuck", "loop", "short_cycle"):
            framed = any(s is not None and s["tag"] in FRAME_TAGS for s in steps)
            if outcome == "stuck":
                msg = f"Focus stuck on {_short(res['selector'])} after {res['presses']} {label} presses"
            elif outcome == "loop":
                msg = (f"Focus loops back to {_short(res['selector'])} at press "
                       f"{res['presses']} before reaching all elements ({label})")
            else:
                msg = (f"Focus returns to the start at press {res['presses']} after "
                       f"{_short(res['selector'])}, having visited only {res['visited']} of "
                       f"~{res['expected']} focusable elements ({label})")
            if framed:
                msg += "; page contains an iframe, focus inside frames cannot be tracked"
                level = "needs-review"
            elif _escape_frees(page, res["cycle"]):
                msg += "; released by Escape (modal dialog?)"
                level = "needs-review"
            else:
                level = "fail"
            lines.append(prefix + msg)
            if level == "fail" or worst == "pass":
                worst = level
        elif outcome == "exhausted":
            lines.append(prefix + f"{label} sequence never ended or wrapped; dynamic content?")
            if worst == "pass":
                worst = "needs-review"

    if worst == "pass":
        return _finding("pass", "")
    return _finding(worst, "\n".join(lines))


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


def run_keyboard_test(snapshots):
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