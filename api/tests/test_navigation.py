from app.crawler.crawler import CrawlStatus, PageSnapshot
from app.scanners.nav_consistency import CHECK_ID, SOURCE, run_nav_consistency_test


def link(text, href):
    return {"tag": "a", "role": None, "text": text, "href": href, "children": []}


def nav(*links):
    return [{"tag": "nav", "role": None, "text": "", "href": None, "children": list(links)}]


def snap(url, nav_structure, status=CrawlStatus.SUCCESS):
    return PageSnapshot(
        url=url,
        dom="<html></html>",
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=1.0,
        status=status,
        final_url=url,
        nav_structure=nav_structure,
    )


MENU = [
    link("Home", "http://t/"),
    link("About", "http://t/about"),
    link("Contact", "http://t/contact"),
]


def test_same_menu_passes():
    a = snap("http://t/a", nav(*MENU))
    b = snap("http://t/b", nav(*MENU))
    findings = run_nav_consistency_test([a, b])
    assert len(findings) == 1
    assert findings[0].status == "pass"
    assert findings[0].source == SOURCE
    assert findings[0].check_id == CHECK_ID


def test_different_order_fails_with_pages_and_links():
    a = snap("http://t/a", nav(*MENU))
    b = snap("http://t/b", nav(MENU[2], MENU[0], MENU[1]))
    f = run_nav_consistency_test([a, b])[0]
    assert f.status == "fail"
    assert "[http://t/b]" in f.evidence
    assert "http://t/a" in f.evidence
    assert "different order" in f.evidence


def test_missing_link_fails():
    a = snap("http://t/a", nav(*MENU))
    b = snap("http://t/b", nav(MENU[0], MENU[1]))
    f = run_nav_consistency_test([a, b])[0]
    assert f.status == "fail"
    assert '"Contact"' in f.evidence


def test_renamed_link_fails():
    a = snap("http://t/a", nav(*MENU))
    b = snap("http://t/b", nav(MENU[0], link("Who we are", "http://t/about/"), MENU[2]))
    f = run_nav_consistency_test([a, b])[0]
    assert f.status == "fail"
    assert '"About" -> "Who we are"' in f.evidence


def test_single_page_not_applicable():
    f = run_nav_consistency_test([snap("http://t/a", nav(*MENU))])[0]
    assert f.status == "not-applicable"


def test_no_nav_not_applicable():
    findings = run_nav_consistency_test([snap("http://t/a", []), snap("http://t/b", [])])
    assert findings[0].status == "not-applicable"


def test_failed_snapshots_are_skipped():
    a = snap("http://t/a", nav(*MENU))
    bad = snap("http://t/bad", [], status=CrawlStatus.CRAWL_FAILED)
    assert run_nav_consistency_test([a, bad])[0].status == "not-applicable"


def test_empty_input_does_not_raise():
    assert run_nav_consistency_test([])[0].status == "not-applicable"

def test_sidebar_menu_is_compared_like_any_other():
    sidebar = {**nav(*MENU)[0], "inAside": True}
    swapped = {**nav(MENU[2], MENU[0], MENU[1])[0], "inAside": True}
    f = run_nav_consistency_test([snap("http://t/a", [sidebar]), snap("http://t/b", [swapped])])[0]
    assert f.status == "fail"
    assert "different order" in f.evidence


def test_unrelated_menus_need_review_not_fail():
    other = nav(link("Blog", "http://t/blog"), link("Shop", "http://t/shop"))
    f = run_nav_consistency_test([snap("http://t/a", nav(*MENU)), snap("http://t/b", other)])[0]
    assert f.status == "needs-review"
    assert "[http://t/b]" in f.evidence


def test_breadcrumb_is_ignored():
    crumbs = nav(link("Home", "http://t/"), link("Docs", "http://t/docs"))
    crumbs[0]["ariaLabel"] = "Breadcrumb"
    a = snap("http://t/a", nav(*MENU) + crumbs)
    b = snap("http://t/b", nav(*MENU))
    assert run_nav_consistency_test([a, b])[0].status == "pass"


def test_unmatched_third_page_is_not_hidden_by_a_pass():
    other = nav(link("Blog", "http://t/blog"), link("Shop", "http://t/shop"))
    pages = [
        snap("http://t/a", nav(*MENU)),
        snap("http://t/b", nav(*MENU)),
        snap("http://t/c", other),
    ]
    f = run_nav_consistency_test(pages)[0]
    assert f.status == "needs-review"
    assert "[http://t/c]" in f.evidence