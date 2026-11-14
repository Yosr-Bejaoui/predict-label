from pathlib import Path

from app.crawler.crawler import CrawlStatus, PageSnapshot

OK_STATUS = next(s for s in CrawlStatus if s != CrawlStatus.CRAWL_FAILED)

UNREACHABLE_URL = "http://127.0.0.1:1/"


def _page(body):
    return "<html><body>" + body + "</body></html>"


CLEAN = _page(
    '<nav><a href="#a">Home</a> <a href="#b">About</a> <a href="#c">Contact</a></nav>'
    "<button>Go</button>"
)

TRAP = _page(
    """
<button id="a">A</button> <input id="b" aria-label="B">
<a href="#x">Outside 1</a> <a href="#y">Outside 2</a>
<script>
const els = [document.getElementById('a'), document.getElementById('b')];
document.addEventListener('keydown', e => {
  if (e.key !== 'Tab') return;
  e.preventDefault();
  const i = els.indexOf(document.activeElement);
  els[(i + (e.shiftKey ? -1 : 1) + 2) % 2].focus();
});
</script>
"""
)

MODAL = _page(
    """
<button id="a">A</button> <input id="b" aria-label="B">
<a href="#x">Outside 1</a> <a href="#y">Outside 2</a>
<script>
const els = [document.getElementById('a'), document.getElementById('b')];
let trapped = true;
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') trapped = false;
  if (e.key !== 'Tab' || !trapped) return;
  e.preventDefault();
  const i = els.indexOf(document.activeElement);
  els[(i + (e.shiftKey ? -1 : 1) + 2) % 2].focus();
});
</script>
"""
)

IFRAME = _page(
    '<a href="#a">Before</a>'
    "<iframe srcdoc=\"<a href='#1'>One</a> <a href='#2'>Two</a> "
    "<a href='#3'>Three</a> <a href='#4'>Four</a>\"></iframe>"
    '<a href="#b">After</a>'
)

NO_FOCUSABLE = _page("<p>No links here</p>")

ONE_LINK = _page('<a href="#a">Only</a>')

TABINDEX = _page(
    '<a href="#c" tabindex="3">Third</a> '
    '<a href="#a" tabindex="1">First</a> '
    '<a href="#b" tabindex="2">Second</a>'
)

FLEX_REVERSE = _page(
    '<div style="display:flex;flex-direction:row-reverse;gap:30px">'
    '<a href="#1">One</a><a href="#2">Two</a><a href="#3">Three</a>'
    "</div>"
)

MANY_REVERSED = _page(
    '<div style="display:flex;flex-direction:row-reverse;gap:30px">'
    + "".join(f'<a href="#l{i}">Link{i}</a>' for i in range(10))
    + "</div>"
)

JUMP_UP = _page(
    '<a href="#a" style="position:absolute;top:300px;left:10px">Lower</a>'
    '<a href="#b" style="position:absolute;top:20px;left:10px">Upper</a>'
)

FIXED_SKIPPED = _page(
    '<a href="#a" style="position:absolute;top:300px;left:10px">Body</a>'
    '<a href="#b" style="position:fixed;top:0;left:10px">Fixed</a>'
)

RTL_OK = (
    '<html dir="rtl"><body>'
    '<a href="#1" style="display:inline-block">One</a> '
    '<a href="#2" style="display:inline-block">Two</a> '
    '<a href="#3" style="display:inline-block">Three</a>'
    "</body></html>"
)

RTL_REVERSED = (
    '<html dir="rtl"><body>'
    '<div style="display:flex;flex-direction:row-reverse;gap:30px">'
    '<a href="#1">One</a><a href="#2">Two</a><a href="#3">Three</a>'
    "</div></body></html>"
)
def write_page(tmp_path, name, html):
    path = Path(tmp_path) / name
    path.write_text(html, encoding="utf-8")
    return path.as_uri()


def make_snapshot(url, failed=False):
    return PageSnapshot(
        url=url,
        dom="",
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=0,
        status=CrawlStatus.CRAWL_FAILED if failed else OK_STATUS,
        final_url=url,
        error="crawl failed" if failed else None,
    )