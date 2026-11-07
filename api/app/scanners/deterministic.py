import csv
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from app.crawler.crawler import CrawlStatus, PageSnapshot

REPO_ROOT = Path(__file__).resolve().parents[3]
AXE_PATH = REPO_ROOT / "node_modules" / "axe-core" / "axe.min.js"
WAVE_API_URL = "https://wave.webaim.org/api/request"
WAVE_REPORT_TYPE = 4
MAPPING_PATH = REPO_ROOT / "data" / "mapping_table_1.csv"


def load_env(filename=".env"):
    for folder in (Path(__file__).resolve().parent, Path.cwd()):
        env_file = folder / filename
        if not env_file.is_file():
            continue
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip().removeprefix("export ").strip()
            value = value.strip().strip("\"'")
            os.environ.setdefault(key, value)
        return env_file
    return None


load_env()


def load_wave_mapping(path=MAPPING_PATH):
    path = Path(path)
    if not path.is_file():
        raise RuntimeError(f"Mapping table not found: {path}")
    lookup = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            for code in (row.get("wave_code") or "").split(";"):
                code = code.strip()
                if not code or code.lower() == "none":
                    continue
                lookup.setdefault(code, []).append({
                    "wcag_id": row["wcag_id"],
                    "wcag_name": row["wcag_name"],
                    "level": row["level"],
                    "scope": row["scope"],
                    "principle": row["principle"],
                    "common_check_id": row["common_check_id"],
                    "axe_rule_id": row["axe_rule_id"],
                    "lighthouse_audit_id": row["lighthouse_audit_id"],
                    "mapping_note": row["mapping_note"],
                })
    return lookup


def _wait_rendered(page):
    try:
        page.wait_for_load_state("networkidle", timeout=10000)
    except PlaywrightTimeout:
        pass


def inject_axe_core(url):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            context = browser.new_context(bypass_csp=True)
            page = context.new_page()
            page.goto(url, wait_until="load", timeout=60000)
            _wait_rendered(page)
            page.add_script_tag(path=AXE_PATH)
            start = time.perf_counter()
            results = page.evaluate("() => axe.run()")
            end = time.perf_counter()
        finally:
            browser.close()
    return results, end - start


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run_lighthouse(url, workdir, categories="accessibility"):
    lighthouse = shutil.which("lighthouse")
    if lighthouse is None:
        raise RuntimeError("lighthouse not found in PATH (npm install -g lighthouse)")

    out = Path(workdir) / "lighthouse_raw.json"
    port = _free_port()
    cmd = [
        lighthouse,
        url,
        "--output=json",
        f"--output-path={out}",
        f"--only-categories={categories}",
        f"--port={port}",
        "--quiet",
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=[f"--remote-debugging-port={port}"])
        try:
            start = time.perf_counter()
            try:
                subprocess.run(cmd, capture_output=True, text=True,
                               encoding="utf-8", timeout=180, check=True)
            except subprocess.CalledProcessError as e:
                raise RuntimeError(f"Lighthouse failed ({e.returncode}): {e.stderr}") from e
            except subprocess.TimeoutExpired as e:
                raise RuntimeError("Lighthouse timed out") from e
            end = time.perf_counter()
        finally:
            browser.close()

    report = json.loads(out.read_text(encoding="utf-8"))
    return report, end - start


def run_wave(url, api_key=None, report_type=WAVE_REPORT_TYPE):
    api_key = api_key or os.environ.get("WAVE_API_KEY")
    if not api_key:
        raise RuntimeError("WAVE API key missing (set the WAVE_API_KEY environment variable)")

    query = urllib.parse.urlencode({
        "key": api_key,
        "url": url,
        "reporttype": report_type,
        "format": "json",
    })
    req = urllib.request.Request(f"{WAVE_API_URL}?{query}",
                                 headers={"User-Agent": "a11y-scanner-wrapper"})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            report = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"WAVE API HTTP error {e.code}: {e.read().decode('utf-8', 'replace')}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError(f"WAVE API request failed: {e}") from e
    except json.JSONDecodeError as e:
        raise RuntimeError("WAVE API returned invalid JSON") from e
    end = time.perf_counter()

    status = report.get("status", {})
    if not status.get("success", False):
        raise RuntimeError(f"WAVE analysis failed: {status.get('error', report)}")

    return report, end - start


def wave_issues(report) -> dict:
    flat = {}
    for category, data in report.get("categories", {}).items():
        for code, item in (data.get("items") or {}).items():
            flat[code] = {
                "category": category,
                "description": item.get("description"),
                "count": item.get("count", 0),
                "xpaths": item.get("xpaths", []),
                "selectors": item.get("selectors", []),
            }
    return flat


def map_wave_to_wcag(report, mapping=None):
    mapping = mapping if mapping is not None else load_wave_mapping()
    by_wcag, unmapped = {}, []

    for code, item in wave_issues(report).items():
        if not item["count"]:
            continue
        finding = {"wave_code": code, **item}
        criteria = mapping.get(code)
        if not criteria:
            unmapped.append(finding)
            continue
        for c in criteria:
            entry = by_wcag.setdefault(c["wcag_id"], {
                "wcag_name": c["wcag_name"],
                "level": c["level"],
                "scope": c["scope"],
                "principle": c["principle"],
                "axe_rule_id": c["axe_rule_id"],
                "lighthouse_audit_id": c["lighthouse_audit_id"],
                "findings": [],
            })
            entry["findings"].append(finding)

    summary = {}
    for entry in by_wcag.values():
        failures = sum(f["count"] for f in entry["findings"]
                       if f["category"] in ("error", "contrast"))
        summary[entry["level"]] = summary.get(entry["level"], 0) + failures

    return {"by_wcag": dict(sorted(by_wcag.items(), key=lambda kv: [int(n) for n in kv[0].split(".")])),
            "unmapped": unmapped,
            "summary": summary}


def run_deterministic_scanners(snapshot: PageSnapshot, api_key: str | None = None) -> dict:
    if snapshot.status == CrawlStatus.CRAWL_FAILED:
        return {
            "axe": {"status": "skipped", "raw": None, "error": "Crawl failed", "time": 0.0},
            "lighthouse": {"status": "skipped", "raw": None, "error": "Crawl failed", "time": 0.0},
            "wave": {"status": "skipped", "raw": None, "mapped": None, "error": "Crawl failed", "time": 0.0},
        }

    # 1. axe-core
    t0 = time.perf_counter()
    try:
        axe_raw, time_a = inject_axe_core(snapshot.url)
        axe_res = {"status": "ok", "raw": axe_raw, "error": None, "time": round(time_a, 2)}
    except Exception as e:
        axe_res = {"status": "error", "raw": None, "error": str(e), "time": round(time.perf_counter() - t0, 2)}

    # 2. Lighthouse
    t0 = time.perf_counter()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            lh_raw, time_l = run_lighthouse(snapshot.url, tmp)
        lh_res = {"status": "ok", "raw": lh_raw, "error": None, "time": round(time_l, 2)}
    except Exception as e:
        lh_res = {"status": "error", "raw": None, "error": str(e), "time": round(time.perf_counter() - t0, 2)}

    # 3. WAVE
    t0 = time.perf_counter()
    effective_key = api_key or os.environ.get("WAVE_API_KEY")
    if not effective_key:
        wave_res = {
            "status": "skipped",
            "raw": None,
            "mapped": None,
            "error": "WAVE API key missing (set the WAVE_API_KEY environment variable)",
            "time": 0.0,
        }
    else:
        try:
            wave_report, time_w = run_wave(snapshot.url, api_key=effective_key)
            wave_res = {
                "status": "ok",
                "raw": wave_report,
                "mapped": map_wave_to_wcag(wave_report),
                "error": None,
                "time": round(time_w, 2),
            }
        except Exception as e:
            wave_res = {
                "status": "error",
                "raw": None,
                "mapped": None,
                "error": str(e),
                "time": round(time.perf_counter() - t0, 2),
            }

    return {
        "axe": axe_res,
        "lighthouse": lh_res,
        "wave": wave_res,
    }


if __name__ == "__main__":
    TEST_URL = "https://www.w3.org/WAI/demos/bad/before/home.html"

    snap = PageSnapshot(
        url=TEST_URL,
        dom="<html><body><h1>Test</h1></body></html>",
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=0.0,
        status=CrawlStatus.SUCCESS,
        final_url=TEST_URL,
    )
    print(f"Snapshot: {len(snap.dom)} chars from {snap.url}")

    final = run_deterministic_scanners(snap)

    Path("reports").mkdir(exist_ok=True)
    Path("reports/scan_raw.json").write_text(
        json.dumps({"url": snap.url, **final}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    axe = final["axe"]["results"]
    lh = final["lighthouse"]["results"]
    print(f"axe: {len(axe['violations'])} violations, {len(axe['passes'])} passes, "
          f"{final['axe']['time']:.1f}s")
    print(f"lighthouse: {round(lh['categories']['accessibility']['score'] * 100)}/100, "
          f"{final['lighthouse']['time']:.1f}s")
    wave = final["wave"]
    if wave:
        cats = wave["results"]["categories"]
        mapped = wave["mapped"]
        print(f"wave: {cats['error']['count']} errors, {cats['contrast']['count']} contrast errors, "
              f"{cats['alert']['count']} alerts, {wave['time']:.1f}s")
        print(f"wave -> WCAG: {len(mapped['by_wcag'])} criteria with findings, "
              f"{len(mapped['unmapped'])} unmapped codes, failures by level {mapped['summary']}")