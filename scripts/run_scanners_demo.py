"""Demo script to run deterministic scanners against a sample page."""

import json
import sys
from pathlib import Path

# Ensure api directory is on sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "api"))

from app.crawler.crawler import CrawlStatus, PageSnapshot  # noqa: E402
from app.scanners.deterministic import load_env, run_deterministic_scanners  # noqa: E402


def main():
    load_env()
    test_url = "https://www.w3.org/WAI/demos/bad/before/home.html"

    snap = PageSnapshot(
        url=test_url,
        dom="<html><body><h1>Test</h1></body></html>",
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=0.0,
        status=CrawlStatus.SUCCESS,
        final_url=test_url,
    )
    print(f"Snapshot: {len(snap.dom)} chars from {snap.url}")

    final = run_deterministic_scanners(snap)

    reports_dir = REPO_ROOT / "reports"
    reports_dir.mkdir(exist_ok=True)
    (reports_dir / "scan_raw.json").write_text(
        json.dumps({"url": snap.url, **final}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    axe = final["axe"].get("raw")
    lh = final["lighthouse"].get("raw")
    if axe:
        print(
            f"axe: {len(axe.get('violations', []))} violations, {len(axe.get('passes', []))} passes, "
            f"{final['axe']['time']:.1f}s"
        )
    if lh:
        score = lh.get("categories", {}).get("accessibility", {}).get("score", 0)
        print(
            f"lighthouse: {round(score * 100)}/100, "
            f"{final['lighthouse']['time']:.1f}s"
        )
    wave = final["wave"]
    if wave and wave.get("raw"):
        cats = wave["raw"].get("categories", {})
        mapped = wave.get("mapped")
        print(
            f"wave: {cats.get('error', {}).get('count', 0)} errors, {cats.get('contrast', {}).get('count', 0)} contrast errors, "
            f"{cats.get('alert', {}).get('count', 0)} alerts, {wave['time']:.1f}s"
        )
        if mapped:
            print(
                f"wave -> WCAG: {len(mapped['by_wcag'])} criteria with findings, "
                f"{len(mapped['unmapped'])} unmapped codes, failures by level {mapped['summary']}"
            )


if __name__ == "__main__":
    main()
