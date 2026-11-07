import asyncio
import csv
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

from app.crawler.crawler import CrawlStatus, PageSnapshot

REPO_ROOT = Path(__file__).resolve().parents[3]
AXE_PATH = REPO_ROOT / "node_modules" / "axe-core" / "axe.min.js"
WAVE_API_URL = "https://wave.webaim.org/api/request"
WAVE_REPORT_TYPE = 4
MAPPING_PATH = REPO_ROOT / "data" / "mapping_table_1.csv"


def load_env(filename=".env"):
    for folder in (REPO_ROOT, Path.cwd()):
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


def _validate_url(url: str) -> None:
    try:
        parsed = urllib.parse.urlparse(url)
    except ValueError as e:
        raise ValueError(f"Invalid URL: {e}") from None
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(
            f"Invalid URL: scheme must be http or https with valid hostname, got {url!r}"
        )


def _redact_wave_key(text: str, key: str | None) -> str:
    if not key:
        return text
    redacted = text.replace(key, "[REDACTED]")
    return re.sub(r"key=[^&\s'\"]+", "key=[REDACTED]", redacted)


def _run_with_playwright(func, *args, **kwargs):
    """Run a sync Playwright operation safely even if an asyncio loop is active."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        result = None
        exception = None

        def worker():
            nonlocal result, exception
            try:
                result = func(*args, **kwargs)
            except BaseException as ex:
                exception = ex

        t = threading.Thread(target=worker, daemon=True)
        t.start()
        t.join()
        if exception:
            raise exception
        return result
    return func(*args, **kwargs)


def _wait_rendered(page):
    try:
        page.wait_for_load_state("networkidle", timeout=10000)
    except PlaywrightTimeout:
        pass


def inject_axe_core(url):
    _validate_url(url)
    if not AXE_PATH.is_file():
        raise RuntimeError(f"axe.min.js not found at {AXE_PATH} (run npm ci)")

    def _do_inject():
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                context = browser.new_context(bypass_csp=True)
                page = context.new_page()
                page.goto(url, wait_until="load", timeout=60000)
                _wait_rendered(page)
                page.add_script_tag(path=str(AXE_PATH))
                start = time.perf_counter()
                try:
                    results = page.evaluate("() => axe.run()")
                except PlaywrightError as e:
                    raise RuntimeError(f"Axe evaluation failed: {e}") from None
                end = time.perf_counter()
            finally:
                browser.close()
        return results, end - start

    return _run_with_playwright(_do_inject)


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run_lighthouse(url, workdir, categories="accessibility"):
    _validate_url(url)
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

    def _do_lighthouse():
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

    return _run_with_playwright(_do_lighthouse)


def run_wave(url, api_key=None, report_type=WAVE_REPORT_TYPE):
    _validate_url(url)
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
        body = e.read().decode("utf-8", "replace")
        msg = f"WAVE API HTTP error {e.code}: {_redact_wave_key(body, api_key)}"
        raise RuntimeError(msg) from None
    except (urllib.error.URLError, TimeoutError) as e:
        msg = f"WAVE API request failed: {_redact_wave_key(str(e), api_key)}"
        raise RuntimeError(msg) from None
    except json.JSONDecodeError:
        raise RuntimeError("WAVE API returned invalid JSON") from None
    end = time.perf_counter()

    status = report.get("status", {})
    if not status.get("success", False):
        err = status.get("error", report)
        raise RuntimeError(f"WAVE analysis failed: {_redact_wave_key(str(err), api_key)}")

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


def run_deterministic_scanners(
    snapshot: PageSnapshot,
    api_key: str | None = None,
    wave_scope: str = "homepage_only",
    is_homepage: bool = True,
) -> dict:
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
    if wave_scope == "none" or (wave_scope == "homepage_only" and not is_homepage):
        wave_res = {
            "status": "skipped",
            "raw": None,
            "mapped": None,
            "error": f"WAVE skipped by wave_scope setting ({wave_scope})",
            "time": 0.0,
        }
    else:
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
