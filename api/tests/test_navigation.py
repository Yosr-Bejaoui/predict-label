from types import SimpleNamespace

from playwright.sync_api import sync_playwright

from app.crawler.crawler import (
    CrawlStatus,
    check_navigation_consistency,
    extract_navigation,
    flatten_nav_items,
)

HOME = [
    ("Home", "https://s.com"),
    ("About", "https://s.com/about"),
    ("Contact", "https://s.com/contact"),
]

def make_page(url, links, label="Main", status=CrawlStatus.SUCCESS):
    if status == CrawlStatus.SUCCESS:
        nav = {
            "tag": "nav", "ariaLabel": label, "text": "", "href": None,
            "children": [
                {"tag": "a", "text": t, "href": h, "children": []}
                for t, h in links
            ],
        }
        nav_structure = [nav]
    else:
        nav_structure = []  # une page échouée n'a pas de menu
    return SimpleNamespace(url=url, final_url=url, status=status,
                           nav_structure=nav_structure)


def test_same_menu_passes():
    pages = [make_page("https://s.com", HOME),
             make_page("https://s.com/about", HOME)]
    assert check_navigation_consistency(pages)["verdict"] == "pass"


def test_spaces_and_trailing_slash_are_ignored():
    same_but_messy = [("Home", "https://s.com/"),
                      ("About", "https://s.com/about/"),
                      ("  Contact  ", "https://s.com/contact")]
    pages = [make_page("https://s.com", HOME),
             make_page("https://s.com/about", same_but_messy)]
    assert check_navigation_consistency(pages)["verdict"] == "pass"


def test_failed_page_is_ignored():
    pages = [make_page("https://s.com", HOME),
             make_page("https://s.com/about", HOME),
             make_page("https://s.com/broken", [], status=CrawlStatus.CRAWL_FAILED)]
    result = check_navigation_consistency(pages)
    assert result["verdict"] == "pass"
    assert result["skipped"] == ["https://s.com/broken"]

def test_different_order_fails():
    swapped = [HOME[0], HOME[2], HOME[1]]
    pages = [make_page("https://s.com", HOME),
             make_page("https://s.com/about", swapped)]
    result = check_navigation_consistency(pages)
    assert result["verdict"] == "fail"
    assert result["issues"][0]["type"] == "order_differs"

def test_missing_nav_fails():
    no_menu = make_page("https://s.com/about", HOME)
    no_menu.nav_structure = []
    pages = [make_page("https://s.com", HOME), no_menu]
    result = check_navigation_consistency(pages)
    assert result["verdict"] == "fail"
    assert result["issues"][0]["type"] == "nav_missing"

def test_missing_link_needs_review():
    pages = [make_page("https://s.com", HOME),
             make_page("https://s.com/about", HOME[:2])]
    result = check_navigation_consistency(pages)
    assert result["verdict"] == "needs-review"
    assert result["issues"][0]["type"] == "links_differ"
    assert result["issues"][0]["missing"] == [HOME[2]]

def test_extra_nav_on_one_page_needs_review():
    page = make_page("https://s.com/about", HOME)
    page.nav_structure.append(
        {"tag": "nav", "ariaLabel": "Breadcrumb", "text": "", "href": None,
         "children": []}
    )
    pages = [make_page("https://s.com", HOME), page]
    result = check_navigation_consistency(pages)
    assert result["verdict"] == "needs-review"
    assert result["issues"][0]["type"] == "nav_only_here"

def test_single_page_needs_review():
    result = check_navigation_consistency([make_page("https://s.com", HOME)])
    assert result["verdict"] == "needs-review"

def test_no_nav_on_homepage_needs_review():
    home = make_page("https://s.com", HOME)
    home.nav_structure = []
    pages = [home, make_page("https://s.com/about", HOME)]
    assert check_navigation_consistency(pages)["verdict"] == "needs-review"

def test_extract_navigation_with_real_browser():
    html = """
    <nav aria-label="Main">
      <ul>
        <li><a href="https://s.com/a#top">  A  </a></li>
        <li><button>Menu</button></li>
      </ul>
    </nav>
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content(html)
        nav = extract_navigation(page)
        browser.close()

    assert len(nav) == 1
    assert nav[0]["ariaLabel"] == "Main"
    assert flatten_nav_items(nav[0]) == [("A", "https://s.com/a"), ("Menu", "")]