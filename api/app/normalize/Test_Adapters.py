import csv
import json
import logging
from collections import Counter
from pathlib import Path

import pytest

from app import config
from app.normalize.Adapters import adapt_wave, load_mapping

RAW_DIR = Path(__file__).parent / "fixtures" / "raw"
WAVE_FIXTURES = sorted(RAW_DIR.glob("wave*.json"))  # adapt the pattern to the real file name

URL = "https://example.com/p1"
MAPPING = {
    "alt_text": {"axe": [], "lighthouse": [], "wave": ["alt_missing", "alt_link_missing"]},
    "contrast_minimum": {"axe": [], "lighthouse": [], "wave": ["contrast"]},
    "link_purpose": {"axe": [], "lighthouse": [], "wave": ["alt_link_missing"]},
    "language_of_page": {"axe": [], "lighthouse": [], "wave": ["language_missing"]},
}


def wave_raw(**cats):
    return {"status": {"success": True},
            "categories": {k: {"items": v} for k, v in cats.items()}}


def it(i, count=2, desc="Missing alternative text"):
    return {"id": i, "count": count, "description": desc}


# ---------------------------------------------------------------- adapt_wave

def test_unsuccessful_status_returns_empty():
    assert adapt_wave({"status": {"success": False}}, URL, MAPPING) == []
    assert adapt_wave({}, URL, MAPPING) == []


def test_raw_none_or_not_a_dict_returns_empty():
    # Phase 4 returns raw=None for a skipped / errored WAVE scan
    assert adapt_wave(None, URL, MAPPING) == []
    assert adapt_wave([], URL, MAPPING) == []


def test_zero_count_item_is_ignored():
    raw = wave_raw(error={"alt_missing": it("alt_missing", 0)})
    assert adapt_wave(raw, URL, MAPPING) == []


def test_phase4_shape_with_xpaths_and_selectors():
    item = {"description": "Missing alt", "count": 2,
            "xpaths": ["/html/body/img"], "selectors": ["img"]}
    raw = {"status": {"success": True}, "categories": {"error": {"items": {"alt_missing": item}}}}
    (f,) = adapt_wave(raw, URL, MAPPING)
    assert f.check_id == "alt_text" and f.status == "fail"


def test_error_and_contrast_are_fail_alert_is_needs_review():
    raw = wave_raw(
        error={"alt_missing": it("alt_missing")},
        contrast={"contrast": it("contrast", 5, "Very low contrast")},
        alert={"language_missing": it("language_missing", 1, "Language missing")},
    )
    got = {(f.check_id, f.status) for f in adapt_wave(raw, URL, MAPPING)}
    assert got == {
        ("alt_text", "fail"),
        ("contrast_minimum", "fail"),
        ("language_of_page", "needs-review"),
    }


def test_other_categories_ignored_and_never_pass():
    raw = wave_raw(
        feature={"alt_missing": it("alt_missing")},
        structure={"alt_missing": it("alt_missing")},
        aria={"alt_missing": it("alt_missing")},
        error={"alt_missing": it("alt_missing")},
    )
    findings = adapt_wave(raw, URL, MAPPING)
    assert len(findings) == 1
    assert all(f.status != "pass" and f.source == "wave" for f in findings)


def test_unknown_id_ignored_with_debug_log(caplog):
    raw = wave_raw(error={"totally_unknown": it("totally_unknown")})
    with caplog.at_level(logging.DEBUG):
        assert adapt_wave(raw, URL, MAPPING) == []
    assert "totally_unknown" in caplog.text


def test_one_wave_id_maps_to_several_checks():
    raw = wave_raw(error={"alt_link_missing": it("alt_link_missing")})
    ids = sorted(f.check_id for f in adapt_wave(raw, URL, MAPPING))
    assert ids == ["alt_text", "link_purpose"]


def test_evidence_prefix_format_and_cut():
    raw = wave_raw(error={"alt_missing": it("alt_missing", 3, "x" * 500)})
    (f,) = adapt_wave(raw, URL, MAPPING)
    assert f.evidence.startswith(f"[{URL}] alt_missing: 3 instance(s).")
    assert len(f.evidence) <= 160 and f.evidence.endswith("...")


def test_empty_description_still_gives_valid_evidence():
    raw = wave_raw(error={"alt_missing": {"id": "alt_missing", "count": 1}})
    (f,) = adapt_wave(raw, URL, MAPPING)
    assert f.evidence.strip()


def test_list_shaped_items_are_tolerated():
    raw = {"status": {"success": True},
           "categories": {"error": {"items": [it("alt_missing")]}}}
    assert len(adapt_wave(raw, URL, MAPPING)) == 1


def test_invalid_check_id_in_mapping_is_skipped(caplog):
    bad = {"Bad-ID": {"axe": [], "lighthouse": [], "wave": ["alt_missing"]}}
    raw = wave_raw(error={"alt_missing": it("alt_missing")})
    with caplog.at_level(logging.WARNING):
        assert adapt_wave(raw, URL, bad) == []
    assert "Bad-ID" in caplog.text


# ------------------------------------------- load_mapping on the real CSV

@pytest.fixture(scope="module")
def real_mapping():
    return load_mapping(config.MAPPING_PATH)


@pytest.fixture(scope="module")
def checklist_rows():
    with open(config.CHECKLIST_PATH, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def test_none_placeholder_never_leaks_into_mapping(real_mapping):
    for check_id, tools in real_mapping.items():
        for tool, ids in tools.items():
            assert "none" not in [i.lower() for i in ids], f"{check_id}/{tool}"
            assert all(i and i == i.strip() for i in ids), f"{check_id}/{tool}"
            assert len(ids) == len(set(ids)), f"{check_id}/{tool}: duplicate id"


def test_alt_text_row_is_parsed(real_mapping):
    assert "alt_missing" in real_mapping["alt_text"]["wave"]
    assert "image-alt" in real_mapping["alt_text"]["axe"]


# ----------------------------------------------- mapping vs checklist

def test_checklist_ids_unique(checklist_rows):
    dups = [i for i, n in Counter(r["common_check_id"] for r in checklist_rows).items() if n > 1]
    assert not dups, f"duplicate common_check_id in checklist: {dups}"


def test_mapping_and_checklist_have_the_same_check_ids(real_mapping, checklist_rows):
    ck = {r["common_check_id"] for r in checklist_rows}
    assert not sorted(set(real_mapping) - ck), f"in mapping, not in checklist: {sorted(set(real_mapping) - ck)}"
    assert not sorted(ck - set(real_mapping)), f"in checklist, not in mapping: {sorted(ck - set(real_mapping))}"


def test_wcag_id_level_scope_agree(real_mapping, checklist_rows):
    with open(config.MAPPING_PATH, newline="", encoding="utf-8-sig") as fh:
        m = {r["common_check_id"]: r for r in csv.DictReader(fh)}
    diffs = [
        (r["common_check_id"], col, m[r["common_check_id"]][col], r[col])
        for r in checklist_rows if r["common_check_id"] in m
        for col in ("wcag_id", "level", "scope")
        if m[r["common_check_id"]][col] != r[col]
    ]
    assert not diffs, f"(check_id, column, mapping, checklist): {diffs}"


# ------------------------------- saved real WAVE response (task W)

@pytest.mark.skipif(not WAVE_FIXTURES, reason="WAVE fixture not saved yet (task W)")
@pytest.mark.parametrize("fixture", WAVE_FIXTURES, ids=lambda p: p.name)
def test_adapt_wave_on_saved_real_response(fixture, real_mapping):
    raw = json.loads(fixture.read_text(encoding="utf-8"))
    url = "https://example.com/saved"
    findings = adapt_wave(raw, url, real_mapping)

    index: dict[str, list[str]] = {}
    for check_id, tools in real_mapping.items():
        for code in tools["wave"]:
            index.setdefault(code, []).append(check_id)
    expected = 0
    for cat in ("error", "contrast", "alert"):
        items = (raw.get("categories", {}).get(cat) or {}).get("items") or {}
        codes = items.keys() if isinstance(items, dict) else [i.get("id") for i in items]
        expected += sum(len(index.get(c, [])) for c in codes)

    assert raw["status"]["success"] is True
    assert expected > 0, "fixture has no mapped error/contrast/alert item: test would be vacuous"
    assert len(findings) == expected, "parsing does not match the real response shape"
    for f in findings:
        assert f.source == "wave"
        assert f.status in {"fail", "needs-review"}
        assert f.check_id in real_mapping
        assert f.evidence.startswith(f"[{url}] ")
        assert len(f.evidence) <= 160