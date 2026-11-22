"""Tout-en-un : scan -> (crawl + agents) -> normalize -> rapport LLM -> controle des inventions.

Usage : python run_real_check.py https://site.com en [--strict] [--no-agents]
  --strict     arret si axe, lighthouse ou wave echoue
  --no-agents  pas de crawl ni d'agents (agent_findings vide)
"""

import logging
import re
import shutil
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "api"))

from api.app.scanners.deterministic import load_env, run_deterministic_scanners

load_env()  # charge .env (cles LLM et WAVE) avant les autres imports

# Les agents loguent leurs erreurs au lieu de planter : on affiche les logs.
logging.basicConfig(level=logging.INFO, format="  [%(levelname)s] %(message)s")

# --- Correctif Windows : lighthouse est un script npm sans extension ---
_orig_which = shutil.which


def _which_win(cmd, *args, **kwargs):
    if cmd == "lighthouse":
        return _orig_which("lighthouse.cmd") or _orig_which(cmd, *args, **kwargs)
    return _orig_which(cmd, *args, **kwargs)


shutil.which = _which_win

from api.app.normalize import adapters
from api.app.normalize.normalize import load_checklist, normalize
from api.app.report.generate import _fallback_report, generate_report
from api.app.report.report_data import allowed_criteria, build_data
from api.app.report.validation import CRITERION_PATTERN

args = [a for a in sys.argv[1:] if not a.startswith("--")]
STRICT = "--strict" in sys.argv
USE_AGENTS = "--no-agents" not in sys.argv
URL = args[0] if len(args) > 0 else "https://example.com"
LANG = args[1] if len(args) > 1 else "en"
MAX_INTERNAL_LINKS = 2  # pages internes en plus de l'accueil
MAX_LLM_TRIES = 4
MAPPING_FILE = ROOT / "data" / "mapping_table_1.csv"
CHECKLIST_FILE = ROOT / "data" / "checklist.csv"

# 1. Scan deterministe (axe, lighthouse, wave) -----------------------
print(f"[1/5] Scan de {URL} (1-2 min)...")
snapshot = SimpleNamespace(url=URL, status="ok")  # le scanner ne lit que ces 2 champs
results = run_deterministic_scanners(snapshot)
raw_deterministic = {}
for tool, res in results.items():
    print(f"  {tool}: {res['status']}" + (f" - {res['error']}" if res["error"] else ""))
    if res["status"] == "ok":
        raw_deterministic[tool] = {URL: res["raw"]}
if not raw_deterministic:
    sys.exit("Aucun scanner n'a reussi.")

failed = [t for t in ("axe", "lighthouse", "wave") if results.get(t, {}).get("status") != "ok"]
if failed:
    print(f"ATTENTION : scanners en echec : {', '.join(failed)}")
    if STRICT:
        sys.exit("Mode --strict : arret car un scanner a echoue.")

# 2. Crawl + agents (optionnel) --------------------------------------
agent_findings = []
pages_scanned = 1
if USE_AGENTS:
    from app.crawler.crawler import CrawlStatus, crawl
    from app.scanners.runner import run_agent_scanners

    print("[2/5] Crawl + agents (clavier, focus, navigation, texte des liens)...")
    all_snaps = crawl(URL, max_internal_links=MAX_INTERNAL_LINKS)
    snapshots = [s for s in all_snaps if s.status == CrawlStatus.SUCCESS]
    for s in all_snaps:
        if s.status != CrawlStatus.SUCCESS:
            print(f"  page ignoree : {s.url} - {s.error}")
    if not snapshots:
        sys.exit("Crawl en echec : aucune page exploitable.")
    agent_findings = run_agent_scanners(snapshots)
    pages_scanned = len(snapshots)
    print(f"  {pages_scanned} page(s), {len(agent_findings)} finding(s) d'agents")
    if not agent_findings:
        print("  Aucun finding : lis les lignes [ERROR]/[WARNING] ci-dessus.")
else:
    print("[2/5] Crawl + agents ignores (--no-agents).")

# 3. Normalisation (deterministe + agents) ---------------------------
print("[3/5] Normalisation...")
mapping = adapters.load_mapping(MAPPING_FILE)
checklist = load_checklist(CHECKLIST_FILE)
normalized = normalize(
    url=URL,
    scanned_at=datetime.now(UTC),
    pages_scanned=pages_scanned,
    raw_deterministic=raw_deterministic,
    agent_findings=agent_findings,
    checklist=checklist,
    mapping=mapping,
)
(ROOT / "real_report.json").write_text(normalized.model_dump_json(indent=2), encoding="utf-8")
print("  Saved real_report.json")

# 4. Rapport LLM ------------------------------------------------------
print(f"[4/5] Generation du rapport ({LANG})...")
rule_names = {
    r["common_check_id"]: r.get("rule_name") or r.get("wcag_name") or r["common_check_id"]
    for r in checklist
}
data = build_data(normalized, rule_names)

report_md = ""
for attempt in range(1, MAX_LLM_TRIES + 1):
    report_md = generate_report(normalized, rule_names, language=LANG)
    n_sec = len(re.findall(r"^## ", report_md, flags=re.MULTILINE))
    if report_md != _fallback_report() and n_sec == 9:
        break
    wait = 30 * attempt
    print(
        f"  Rapport invalide ou de secours (essai {attempt}/{MAX_LLM_TRIES}), "
        f"nouvel essai dans {wait}s..."
    )
    time.sleep(wait)
else:
    sys.exit("LLM indisponible apres plusieurs essais. Reessaie plus tard.")

host = urlparse(URL).netloc.replace(":", "_")
out = ROOT / "docs" / "report_samples" / f"real_{host}_{LANG}.md"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(report_md, encoding="utf-8")
print(f"  Saved {out}")

# 5. Controle des inventions -----------------------------------------
print("[5/5] Controle des inventions...")
checks = data["required_checks"] + data["optional_checks"]
problems = []

for c in sorted(set(CRITERION_PATTERN.findall(report_md)) - allowed_criteria(data)):
    problems.append(f"Critere invente : {c}")

if re.search(r"[\u0660-\u0669\u06f0-\u06f9]", report_md):
    problems.append("Chiffres arabes-indiens trouves (la regle 2 demande 0-9)")

n_sections = len(re.findall(r"^## ", report_md, flags=re.MULTILINE))
if n_sections != 9:
    problems.append(f"9 sections attendues, {n_sections} trouvees")

for c in checks:
    if c["status"] in ("fail", "needs-review") and c["wcag_criterion"] not in report_md:
        problems.append(f"Critere {c['status']} absent du rapport : {c['wcag_criterion']}")

ok_pct = {round(c["confidence"] * 100) for c in checks if "confidence" in c}
for raw in re.findall(r"(\d+(?:[.,]\d+)?)\s*[%\u066a]", report_md):
    if round(float(raw.replace(",", "."))) not in ok_pct:
        problems.append(f"Pourcentage absent de DATA : {raw}%")

known = data["url"] + " ".join(c.get("evidence", "") for c in checks)
for u in re.findall(r"https?://[^\s)>\]\"']+", report_md):
    if u.rstrip(".,") not in known:
        problems.append(f"URL absente de DATA : {u}")

used_tools = {s for c in normalized.checks for s in c.sources}
for tool in ("axe-core", "lighthouse", "wave", "pa11y", "tenon", "sortsite"):
    if tool in report_md.lower() and tool not in used_tools:
        problems.append(f"Outil cite mais absent des sources : {tool}")

for phrase in (
    "is compliant",
    "is accessible",
    "fully accessible",
    "conforms to",
    "est conforme",
    "est accessible",
):
    if phrase in report_md.lower():
        problems.append(f"Affirmation interdite : '{phrase}'")

for status, n in data["counts"].items():
    if str(n) not in report_md:
        problems.append(f"Compteur {status} ({n}) introuvable dans le rapport")

# Infos utiles pour la relecture
passed = [c["wcag_criterion"] for c in checks if c["status"] == "pass"]
print("Criteres pass :", ", ".join(passed) or "aucun")
print("Checks par outil :", dict(Counter(s for c in normalized.checks for s in c.sources)))

if problems:
    print(f"\n{len(problems)} probleme(s) :")
    for p in problems:
        print(f"  - {p}")
    sys.exit(1)
print("\nAucune invention detectee par les controles automatiques.")
print("Relis quand meme le rapport avec real_report.json a cote.")
