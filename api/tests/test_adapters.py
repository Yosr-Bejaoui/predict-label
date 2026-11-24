import csv
import json
import logging
from collections import Counter
from pathlib import Path

import pytest

from app import config
from app.normalize.adapters import (
    adapt_axe,
    adapt_lighthouse,
    adapt_wave,
    build_findings,
    build_reverse_index,
    load_mapping,
)

RAW_DIR = Path(__file__).parent / "fixtures" / "raw"
WAVE_FIXTURES = sorted(RAW_DIR.glob("wave*.json"))  # adapt the pattern to the real file name

URL = "https://example.com/p1"
SAMPLE_URL = "http://localhost:8765/a11y_sample.html"

# ---- wave mapping (B2) ----
MAPPING = {
    "alt_text": {"axe": [], "lighthouse": [], "wave": ["alt_missing", "alt_link_missing"]},
    "contrast_minimum": {"axe": [], "lighthouse": [], "wave": ["contrast"]},
    "link_purpose": {"axe": [], "lighthouse": [], "wave": ["alt_link_missing"]},
    "language_of_page": {"axe": [], "lighthouse": [], "wave": ["language_missing"]},
}

# ---- axe / lighthouse mappings (B1) ----
SHARED_MAPPING = {
    "labels_instructions": {"axe": ["label"], "lighthouse": [], "wave": ["label_missing"]},
    "name_role_value": {"axe": ["label", "button-name"], "lighthouse": [], "wave": []},
    "alt_text": {"axe": ["image-alt"], "lighthouse": [], "wave": []},
}
AXE_MAPPING = {
    "alt_text": {"axe": ["image-alt"], "lighthouse": [], "wave": []},
    "labels_instructions": {"axe": ["label"], "lighthouse": [], "wave": []},
    "name_role_value": {"axe": ["label", "button-name"], "lighthouse": [], "wave": []},
    "contrast_min": {"axe": ["color-contrast"], "lighthouse": [], "wave": []},
    "page_title": {"axe": ["document-title"], "lighthouse": [], "wave": []},
}
LH_MAPPING = {
    "alt_text": {"axe": [], "lighthouse": ["image-alt"], "wave": []},
    "labels_instructions": {"axe": [], "lighthouse": ["label"], "wave": []},
    "name_role_value": {"axe": [], "lighthouse": ["label", "button-name"], "wave": []},
    "page_title": {"axe": [], "lighthouse": ["document-title"], "wave": []},
    "focus_order": {"axe": [], "lighthouse": ["tabindex"], "wave": []},
}

HEADER = (
    "wcag_id,wcag_name,level,scope,principle,common_check_id,coverage_guess,"
    "axe_rule_id,lighthouse_audit_id,wave_code,covered_by_tool,review_flag,mapping_note,verified\n"
)


def wave_raw(**cats):
    return {"status": {"success": True},
            "categories": {k: {"items": v} for k, v in cats.items()}}


def it(i, count=2, desc="Missing alternative text"):
    return {"id": i, "count": count, "description": desc}


def _write(tmp_path: Path, rows: str) -> Path:
    p = tmp_path / "mapping.csv"
    p.write_text(HEADER + rows, encoding="utf-8")
    return p


def _by_check(findings):
    out = {}
    for f in findings:
        out.setdefault(f.check_id, []).append(f)
    return out


def _lh(**audits):
    return {"audits": audits}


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
    assert f.evidence.endswith("...")


def test_wave_cuts_detail_before_adding_long_page_prefix():
    url = "h" * 150
    raw = wave_raw(error={"alt_missing": it("alt_missing", 3, "d" * 300)})
    (f,) = adapt_wave(raw, url, MAPPING)
    assert f.evidence == f"[{url}] " + ("alt_missing: 3 instance(s). " + "d" * 300)[:157] + "..."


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


def test_real_mapping_shared_raw_ids(real_mapping):
    assert "label" in real_mapping["labels_instructions"]["axe"]
    assert "label" in real_mapping["name_role_value"]["axe"]
    assert real_mapping["captions_live"] == {"axe": [], "lighthouse": [], "wave": []}
    assert real_mapping["contrast_min"]["wave"] == ["contrast"]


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


# ------------------------------- load_mapping on small hand-made CSVs

def test_load_mapping_splits_and_strips(tmp_path):
    p = _write(tmp_path, '1.1.1,Alt,A,required,P,alt-text,deterministic,"image-alt; input-image-alt",image-alt,alt_missing,yes,,,\n')
    m = load_mapping(p)
    assert m["alt-text"]["axe"] == ["image-alt", "input-image-alt"]
    assert m["alt-text"]["lighthouse"] == ["image-alt"]
    assert m["alt-text"]["wave"] == ["alt_missing"]


def test_load_mapping_always_has_three_keys(tmp_path):
    p = _write(tmp_path, "1.4.3,Contrast,AA,required,P,contrast,deterministic,color-contrast,,,yes,,,\n")
    m = load_mapping(p)
    assert set(m["contrast"]) == {"axe", "lighthouse", "wave"}
    assert m["contrast"]["lighthouse"] == []
    assert m["contrast"]["wave"] == []


def test_load_mapping_ignores_empty_cells(tmp_path):
    p = _write(tmp_path, "1.1.1,A,A,r,P,alt-text,d,image-alt;;,,,y,,,\n")
    assert load_mapping(p)["alt-text"]["axe"] == ["image-alt"]


def test_load_mapping_ignores_none_markers(tmp_path):
    p = _write(tmp_path, "1.2.4,Captions,AA,required,P,captions_live,agent,none,None,none,no,,,\n")
    assert load_mapping(p)["captions_live"] == {"axe": [], "lighthouse": [], "wave": []}


def test_load_mapping_duplicate_check_id_raises(tmp_path):
    p = _write(
        tmp_path,
        "1.1.1,A,A,r,P,alt-text,d,image-alt,,,y,,,\n"
        "1.1.1,A,A,r,P,alt-text,d,area-alt,,,y,,,\n",
    )
    with pytest.raises(ValueError):
        load_mapping(p)


# ------------------------------------------------ shared helpers

def test_reverse_index_shared_raw_id():
    idx = build_reverse_index(SHARED_MAPPING, "axe")
    assert idx["label"] == ["labels_instructions", "name_role_value"]
    assert idx["image-alt"] == ["alt_text"]
    assert "label_missing" not in idx  # wave id, not axe


def test_reverse_index_empty_tool():
    assert build_reverse_index(SHARED_MAPPING, "lighthouse") == {}


def test_build_findings_one_per_check_id():
    idx = build_reverse_index(SHARED_MAPPING, "axe")
    fs = build_findings(idx, "label", "axe-core", "fail", "https://x.test/a", "label: 1 element(s)")
    assert [f.check_id for f in fs] == ["labels_instructions", "name_role_value"]
    assert all(f.source == "axe-core" and f.status == "fail" for f in fs)
    assert all(f.evidence == "[https://x.test/a] label: 1 element(s)" for f in fs)


def test_build_findings_default_detail_is_raw_id():
    idx = build_reverse_index(SHARED_MAPPING, "axe")
    fs = build_findings(idx, "image-alt", "axe-core", "pass", "https://x.test/")
    assert fs[0].evidence == "[https://x.test/] image-alt"


def test_build_findings_cuts_detail_not_page_prefix():
    idx = build_reverse_index(SHARED_MAPPING, "axe")
    url = "h" * 150
    detail = "d" * 300
    (finding,) = build_findings(idx, "image-alt", "axe-core", "fail", url, detail)
    assert finding.evidence == f"[{url}] " + ("d" * 157) + "..."
    assert finding.evidence.startswith(f"[{url}] ")


def test_build_findings_short_url_and_detail_are_unchanged():
    idx = build_reverse_index(SHARED_MAPPING, "axe")
    (finding,) = build_findings(
        idx, "image-alt", "axe-core", "fail", "https://x.test", "short detail"
    )
    assert finding.evidence == "[https://x.test] short detail"


def test_build_findings_unknown_id_returns_empty(caplog):
    idx = build_reverse_index(SHARED_MAPPING, "axe")
    with caplog.at_level(logging.DEBUG):
        assert build_findings(idx, "nope", "axe-core", "fail", "https://x.test/") == []
    assert "nope" in caplog.text


# ------------------------------------------------ adapt_axe

@pytest.mark.parametrize("raw", [None, [], "not-json"])
def test_axe_none_and_non_dict_raw_return_empty(raw):
    assert adapt_axe(raw, URL, AXE_MAPPING) == []


def test_axe_empty_dict_raw_returns_empty():
    assert adapt_axe({}, URL, AXE_MAPPING) == []

def test_axe_violation_is_fail():
    raw = {"violations": [{
        "id": "image-alt", "help": "Images must have alternative text",
        "nodes": [{"target": ["#hero", "img"]}, {"target": ["img.b"]}],
    }]}
    (f,) = adapt_axe(raw, URL, AXE_MAPPING)
    assert (f.check_id, f.source, f.status) == ("alt_text", "axe-core", "fail")
    assert f.evidence == (
        f"[{URL}] image-alt: 2 element(s), e.g. #hero img. Images must have alternative text"
    )


def test_axe_incomplete_is_needs_review():
    raw = {"incomplete": [{"id": "color-contrast", "help": "Elements must have sufficient contrast"}]}
    (f,) = adapt_axe(raw, URL, AXE_MAPPING)
    assert f.status == "needs-review"
    assert f.evidence == (
        f"[{URL}] axe could not decide color-contrast: Elements must have sufficient contrast"
    )


def test_axe_pass_and_inapplicable():
    raw = {"passes": [{"id": "document-title"}], "inapplicable": [{"id": "image-alt"}]}
    by_check = {f.check_id: f for f in adapt_axe(raw, URL, AXE_MAPPING)}
    assert by_check["page_title"].status == "pass"
    assert by_check["page_title"].evidence == f"[{URL}] document-title"
    assert by_check["alt_text"].status == "not-applicable"
    assert by_check["alt_text"].evidence == f"[{URL}] image-alt"


def test_axe_unknown_id_is_ignored():
    raw = {"violations": [{"id": "not-in-mapping", "help": "x", "nodes": []}]}
    assert adapt_axe(raw, URL, AXE_MAPPING) == []


def test_axe_one_item_two_check_ids():
    raw = {"violations": [{"id": "label", "help": "Form elements must have labels",
                           "nodes": [{"target": ["#email"]}]}]}
    fs = adapt_axe(raw, URL, AXE_MAPPING)
    assert sorted(f.check_id for f in fs) == ["labels_instructions", "name_role_value"]
    assert all(f.evidence.startswith(f"[{URL}] ") for f in fs)


def test_axe_missing_lists_and_empty_nodes():
    assert adapt_axe({}, URL, AXE_MAPPING) == []
    raw = {"violations": [{"id": "image-alt", "help": "", "nodes": []}]}
    (f,) = adapt_axe(raw, URL, AXE_MAPPING)
    assert f.evidence == f"[{URL}] image-alt: 0 element(s)."


def test_axe_nested_target_is_flattened():
    raw = {"violations": [{"id": "image-alt", "help": "h",
                           "nodes": [{"target": [["iframe#a", "img"]]}]}]}
    (f,) = adapt_axe(raw, URL, AXE_MAPPING)
    assert "e.g. iframe#a img." in f.evidence


# ------------------------------------------------ adapt_lighthouse

@pytest.mark.parametrize("raw", [None, [], "not-json"])
def test_lighthouse_none_and_non_dict_raw_return_empty(raw):
    assert adapt_lighthouse(raw, URL, LH_MAPPING) == []


def test_lighthouse_empty_dict_raw_returns_empty():
    assert adapt_lighthouse({}, URL, LH_MAPPING) == []

def test_lighthouse_binary_pass():
    raw = _lh(**{"document-title": {"scoreDisplayMode": "binary", "score": 1, "title": "Has title"}})
    (f,) = adapt_lighthouse(raw, URL, LH_MAPPING)
    assert (f.check_id, f.source, f.status) == ("page_title", "lighthouse", "pass")
    assert f.evidence == f"[{URL}] document-title"


def test_lighthouse_binary_fail_with_items():
    raw = _lh(**{"image-alt": {
        "scoreDisplayMode": "binary", "score": 0, "title": "Images have alt",
        "details": {"items": [{}, {}, {}]},
    }})
    (f,) = adapt_lighthouse(raw, URL, LH_MAPPING)
    assert f.status == "fail"
    assert f.evidence == f"[{URL}] image-alt: Images have alt; 3 item(s)"


def test_lighthouse_fail_without_details():
    raw = _lh(**{"image-alt": {"scoreDisplayMode": "binary", "score": 0, "title": "Images have alt"}})
    (f,) = adapt_lighthouse(raw, URL, LH_MAPPING)
    assert f.evidence == f"[{URL}] image-alt: Images have alt"


def test_lighthouse_numeric_partial_score_is_fail():
    raw = _lh(**{"image-alt": {"scoreDisplayMode": "numeric", "score": 0.5, "title": "T",
                               "details": {"items": [{}]}}})
    (f,) = adapt_lighthouse(raw, URL, LH_MAPPING)
    assert f.status == "fail"


def test_lighthouse_not_applicable():
    raw = _lh(**{"image-alt": {"scoreDisplayMode": "notApplicable", "score": None}})
    (f,) = adapt_lighthouse(raw, URL, LH_MAPPING)
    assert f.status == "not-applicable"
    assert f.evidence == f"[{URL}] image-alt"


def test_lighthouse_error_is_needs_review():
    raw = _lh(**{"image-alt": {"scoreDisplayMode": "error", "errorMessage": "Timeout"}})
    (f,) = adapt_lighthouse(raw, URL, LH_MAPPING)
    assert f.status == "needs-review"
    assert f.evidence == f"[{URL}] image-alt: Timeout"
    raw = _lh(**{"image-alt": {"scoreDisplayMode": "error"}})
    (f,) = adapt_lighthouse(raw, URL, LH_MAPPING)
    assert f.evidence.endswith("image-alt: Lighthouse could not run this audit")


def test_lighthouse_manual_and_informative_ignored():
    raw = _lh(
        tabindex={"scoreDisplayMode": "manual", "score": None},
        **{"document-title": {"scoreDisplayMode": "informative", "score": None}},
    )
    assert adapt_lighthouse(raw, URL, LH_MAPPING) == []


def test_lighthouse_unknown_id_and_null_score_ignored():
    raw = _lh(**{
        "not-in-mapping": {"scoreDisplayMode": "binary", "score": 0, "title": "x"},
        "image-alt": {"scoreDisplayMode": "binary", "score": None},
    })
    assert adapt_lighthouse(raw, URL, LH_MAPPING) == []
    assert adapt_lighthouse({}, URL, LH_MAPPING) == []


def test_lighthouse_one_item_two_check_ids():
    raw = _lh(label={"scoreDisplayMode": "binary", "score": 0, "title": "Labels",
                     "details": {"items": [{}]}})
    fs = adapt_lighthouse(raw, URL, LH_MAPPING)
    assert sorted(f.check_id for f in fs) == ["labels_instructions", "name_role_value"]
    assert all(f.evidence.startswith(f"[{URL}] ") for f in fs)


# ------------------------------- saved real axe / lighthouse responses

def test_real_axe_sample(real_mapping):
    raw = json.loads((RAW_DIR / "axe_sample.json").read_text(encoding="utf-8"))
    findings = adapt_axe(raw, SAMPLE_URL, real_mapping)
    assert findings
    assert all(f.source == "axe-core" for f in findings)
    assert all(f.evidence.startswith(f"[{SAMPLE_URL}] ") for f in findings)
    by = _by_check(findings)
    for check in ("alt_text", "page_title", "lang_page"):
        assert any(f.status == "fail" for f in by[check]), check
    # one raw id (label) gives one finding per check_id
    assert "labels_instructions" in by and "name_role_value" in by
    assert "contrast_min" in by  # fail or needs-review depending on the rendering


def test_real_lighthouse_sample(real_mapping):
    raw = json.loads((RAW_DIR / "lighthouse_sample.json").read_text(encoding="utf-8"))
    findings = adapt_lighthouse(raw, SAMPLE_URL, real_mapping)
    assert findings
    assert all(f.source == "lighthouse" for f in findings)
    assert all(f.evidence.startswith(f"[{SAMPLE_URL}] ") for f in findings)
    by = _by_check(findings)
    for check in ("alt_text", "page_title", "lang_page"):
        assert any(f.status == "fail" for f in by[check]), check
    assert any(f.status == "not-applicable" for f in by["captions_prerecorded"])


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