import csv
import json
from pathlib import Path

import pytest

from app.normalize.adapters import (
    EMPTY_MARKERS,
    TOOLS,
    adapt_axe,
    adapt_lighthouse,
    build_findings,
    build_reverse_index,
    load_mapping,
)

HEADER = "wcag_id,wcag_name,level,scope,principle,common_check_id,coverage_guess,axe_rule_id,lighthouse_audit_id,wave_code,covered_by_tool,review_flag,mapping_note,verified\n"
AXE_MAPPING = {
    "alt_text": {"axe": ["image-alt"], "lighthouse": [], "wave": []},
    "labels_instructions": {"axe": ["label"], "lighthouse": [], "wave": []},
    "name_role_value": {"axe": ["label", "button-name"], "lighthouse": [], "wave": []},
    "contrast_min": {"axe": ["color-contrast"], "lighthouse": [], "wave": []},
    "page_title": {"axe": ["document-title"], "lighthouse": [], "wave": []},
}

MAPPING = {
    "labels_instructions": {"axe": ["label"], "lighthouse": [], "wave": ["label_missing"]},
    "name_role_value": {"axe": ["label", "button-name"], "lighthouse": [], "wave": []},
    "alt_text": {"axe": ["image-alt"], "lighthouse": [], "wave": []},
}

LH_MAPPING = {
    "alt_text": {"axe": [], "lighthouse": ["image-alt"], "wave": []},
    "labels_instructions": {"axe": [], "lighthouse": ["label"], "wave": []},
    "name_role_value": {"axe": [], "lighthouse": ["label", "button-name"], "wave": []},
    "page_title": {"axe": [], "lighthouse": ["document-title"], "wave": []},
    "focus_order": {"axe": [], "lighthouse": ["tabindex"], "wave": []},
}
URL = "https://x.test/p1"
RAW_DIR = Path(__file__).resolve().parent / "fixtures" / "raw"
MAPPING_CSV = Path(__file__).resolve().parents[2] / "data" / "mapping_table_1.csv"
SAMPLE_URL = "http://localhost:8765/a11y_sample.html"

CHECKLIST_CSV = MAPPING_CSV.parent / "checklist.csv"

def _write(tmp_path: Path, rows: str) -> Path:
    p = tmp_path / "mapping.csv"
    p.write_text(HEADER + rows, encoding="utf-8")
    return p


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


def test_load_mapping_ignores_empty_cells_and_merges_duplicates(tmp_path):
    p = _write(
        tmp_path,
        "1.1.1,A,A,r,P,alt-text,d,image-alt;;,,,y,,,\n"
        "1.1.1,A,A,r,P,alt-text,d,image-alt;area-alt,,,y,,,\n",
    )
    assert load_mapping(p)["alt-text"]["axe"] == ["image-alt", "area-alt"]


def test_load_mapping_missing_column_raises(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_mapping(p)



def test_reverse_index_shared_raw_id():
    idx = build_reverse_index(MAPPING, "axe")
    assert idx["label"] == ["labels_instructions", "name_role_value"]
    assert idx["image-alt"] == ["alt_text"]
    assert "label_missing" not in idx  # wave id, not axe


def test_reverse_index_empty_tool():
    assert build_reverse_index(MAPPING, "lighthouse") == {}


def test_build_findings_one_per_check_id():
    idx = build_reverse_index(MAPPING, "axe")
    fs = build_findings(idx, "label", "axe-core", "fail", "https://x.test/a", "label: 1 element(s)")
    assert [f.check_id for f in fs] == ["labels_instructions", "name_role_value"]
    assert all(f.source == "axe-core" and f.status == "fail" for f in fs)
    assert all(f.evidence == "[https://x.test/a] label: 1 element(s)" for f in fs)


def test_build_findings_default_detail_is_raw_id():
    idx = build_reverse_index(MAPPING, "axe")
    fs = build_findings(idx, "image-alt", "axe-core", "pass", "https://x.test/")
    assert fs[0].evidence == "[https://x.test/] image-alt"


def test_build_findings_unknown_id_returns_empty(caplog):
    idx = build_reverse_index(MAPPING, "axe")
    with caplog.at_level("DEBUG"):
        assert build_findings(idx, "nope", "axe-core", "fail", "https://x.test/") == []
    assert "nope" in caplog.text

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
    assert f.evidence == f"[{URL}] axe could not decide color-contrast: Elements must have sufficient contrast"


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


def _lh(**audits):
    return {"audits": audits}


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


def _by_check(findings):
    out = {}
    for f in findings:
        out.setdefault(f.check_id, []).append(f)
    return out

def test_real_axe_sample():
    raw = json.loads((RAW_DIR / "axe_sample.json").read_text(encoding="utf-8"))
    findings = adapt_axe(raw, SAMPLE_URL, load_mapping(MAPPING_CSV))
    assert findings
    assert all(f.source == "axe-core" for f in findings)
    assert all(f.evidence.startswith(f"[{SAMPLE_URL}] ") for f in findings)
    by = _by_check(findings)
    for check in ("alt_text", "page_title", "lang_page"):
        assert any(f.status == "fail" for f in by[check]), check
    # un même id brut (label) donne un finding par check_id
    assert "labels_instructions" in by and "name_role_value" in by
    assert "contrast_min" in by  # fail ou needs-review selon le rendu


def test_real_lighthouse_sample():
    raw = json.loads((RAW_DIR / "lighthouse_sample.json").read_text(encoding="utf-8"))
    findings = adapt_lighthouse(raw, SAMPLE_URL, load_mapping(MAPPING_CSV))
    assert findings
    assert all(f.source == "lighthouse" for f in findings)
    assert all(f.evidence.startswith(f"[{SAMPLE_URL}] ") for f in findings)
    by = _by_check(findings)
    for check in ("alt_text", "page_title", "lang_page"):
        assert any(f.status == "fail" for f in by[check]), check
    assert any(f.status == "not-applicable" for f in by["captions_prerecorded"])

def test_load_mapping_ignores_none_markers(tmp_path):
    p = _write(tmp_path, "1.2.4,Captions,AA,required,P,captions_live,agent,none,None,none,no,,,\n")
    assert load_mapping(p)["captions_live"] == {"axe": [], "lighthouse": [], "wave": []}


def test_real_mapping_is_well_formed():
    m = load_mapping(MAPPING_CSV)
    assert len(m) == 78
    for check_id, entry in m.items():
        assert set(entry) == set(TOOLS)
        for tool, ids in entry.items():
            for raw_id in ids:
                assert raw_id == raw_id.strip() and raw_id
                assert raw_id.lower() not in EMPTY_MARKERS, (check_id, tool, raw_id)
            assert len(ids) == len(set(ids))


def test_real_mapping_check_ids_exist_in_checklist():
    with open(CHECKLIST_CSV, newline="", encoding="utf-8-sig") as f:
        ids = {row["common_check_id"].strip() for row in csv.DictReader(f)}
    assert set(load_mapping(MAPPING_CSV)) <= ids


def test_real_mapping_shared_raw_ids():
    m = load_mapping(MAPPING_CSV)
    assert "label" in m["labels_instructions"]["axe"] and "label" in m["name_role_value"]["axe"]
    assert m["contrast_min"]["wave"] == ["contrast"]