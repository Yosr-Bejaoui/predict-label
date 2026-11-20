
import hashlib
import json
from pathlib import Path

CACHE_DIR = Path(".cache")


def cache_key(data, language, prompt_version, model):
    content = {
        "data": data,
        "language": language,
        "prompt_version": prompt_version,
        "model": model
    }

    serialized = json.dumps(
        content,
        sort_keys=True,
        ensure_ascii=False
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def get_cached_report(key):
    path = CACHE_DIR / f"{key}.md"

    if path.exists():
        return path.read_text(encoding="utf-8")

    return None


def save_cached_report(key, report):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    path = CACHE_DIR / f"{key}.md"

    path.write_text(report, encoding="utf-8")
