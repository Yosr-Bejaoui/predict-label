# Navigation consistency accessibility scanner (Phase 4).

import logging

from app.crawler.crawler import CrawlStatus, PageSnapshot
from app.schemas import Finding

logger = logging.getLogger(__name__)

SOURCE = "nav_consistency_test"
CHECK_ID = "nav_consistent"

SECONDARY_WORDS = (
    "breadcrumb", "fil d'ariane", "pagination", "social",
    "table of contents", "sommaire", "language", "langue",
)
MIN_COMMON = 2
MIN_RATIO = 0.5


def normalize_text(text):
    return " ".join((text or "").split())


def normalize_href(href):
    return (href or "").rstrip("/")


def _collect(node, items):
    if not isinstance(node, dict):
        return
    tag = node.get("tag")
    role = node.get("role")
    if tag == "a" or role == "link":
        items.append((normalize_text(node.get("text")), normalize_href(node.get("href"))))
    elif tag == "button" or role == "button":
        items.append((normalize_text(node.get("text")), ""))
    for child in node.get("children") or []:
        _collect(child, items)


def flatten_nav_items(nav_structure):
    raw = []
    for tree in nav_structure or []:
        _collect(tree, raw)
    seen = set()
    items = []
    for text, href in raw:
        if not text or text in seen:
            continue
        seen.add(text)
        items.append((text, href))
    return items


def _label(tree):
    return normalize_text(tree.get("ariaLabel") or "").lower()


def extract_navs(nav_structure):
    """Every usable nav of a page as [(text, href), ...], wherever it is in the page."""
    navs = []
    for tree in nav_structure or []:
        if not isinstance(tree, dict):
            continue
        if any(word in _label(tree) for word in SECONDARY_WORDS):
            continue
        items = flatten_nav_items([tree])
        if len(items) >= 2:
            navs.append(items)
    return navs


def _common_count(a, b):
    b_texts = {t for t, _ in b}
    b_hrefs = {h for _, h in b if h}
    return sum(1 for t, h in a if t in b_texts or (h and h in b_hrefs))


def _best_match(ref_nav, candidates):
    best, best_common = None, 0
    for cand in candidates:
        common = _common_count(ref_nav, cand)
        if common > best_common:
            best, best_common = cand, common
    if best is None:
        return None
    if best_common >= MIN_COMMON and best_common / min(len(ref_nav), len(best)) >= MIN_RATIO:
        return best
    return None


def compare_navs(ref_items, items):
    ref_texts = [t for t, _ in ref_items]
    texts = [t for t, _ in items]
    ref_by_href = {h: t for t, h in ref_items if h}

    renamed = []
    renamed_old, renamed_new = set(), set()
    for text, href in items:
        if text not in ref_texts and href and href in ref_by_href:
            old = ref_by_href[href]
            renamed.append((old, text))
            renamed_old.add(old)
            renamed_new.add(text)

    missing = [t for t in ref_texts if t not in texts and t not in renamed_old]
    added = [t for t in texts if t not in ref_texts and t not in renamed_new]
    common_ref = [t for t in ref_texts if t in texts]
    common_page = [t for t in texts if t in ref_texts]

    problems = []
    if common_ref != common_page:
        problems.append(
            "different order (reference: "
            + " > ".join(common_ref)
            + "; this page: "
            + " > ".join(common_page)
            + ")"
        )
    if missing:
        problems.append("missing links: " + ", ".join(f'"{t}"' for t in missing))
    if added:
        problems.append("links not in reference: " + ", ".join(f'"{t}"' for t in added))
    for old, new in renamed:
        problems.append(f'link renamed: "{old}" -> "{new}"')
    return problems


def run_nav_consistency_test(snapshots: list[PageSnapshot]) -> list[Finding]:
    pages = []
    for snap in snapshots or []:
        try:
            if snap.status == CrawlStatus.CRAWL_FAILED:
                continue
            navs = extract_navs(getattr(snap, "nav_structure", []))
            if navs:
                pages.append((snap.url, navs))
        except Exception:
            logger.exception("nav_consistency: could not read navigation of a page")

    if len(pages) < 2:
        return [
            Finding(
                check_id=CHECK_ID,
                source=SOURCE,
                status="not-applicable",
                evidence="Fewer than two pages with a navigation menu: nothing to compare.",
            )
        ]

    ref_url, ref_navs = pages[0]
    lines, unmatched = [], []
    for url, navs in pages[1:]:
        problems = []
        matched = False
        for index, ref_nav in enumerate(ref_navs, start=1):
            try:
                match = _best_match(ref_nav, navs)
                if match is None:
                    continue
                matched = True
                problems += [f"menu {index}: {p}" for p in compare_navs(ref_nav, match)]
            except Exception:
                logger.exception("nav_consistency: comparison failed")
        if not matched:
            unmatched.append(url)
        elif problems:
            lines.append(f"[{url}] Navigation differs from [{ref_url}]: " + "; ".join(problems))

    if lines:
        return [Finding(check_id=CHECK_ID, source=SOURCE, status="fail", evidence="\n".join(lines))]
    if unmatched:
        evidence = "\n".join(
            f"[{u}] Menus share too few links with [{ref_url}] to be matched automatically; "
            "check consistency manually."
            for u in unmatched
        )
        return [Finding(check_id=CHECK_ID, source=SOURCE, status="needs-review", evidence=evidence)]
    return [Finding(check_id=CHECK_ID, source=SOURCE, status="pass")]