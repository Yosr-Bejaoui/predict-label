import pathlib
import requests

WAVE_ENDPOINT = "https://wave.webaim.org/api/request"


def _load_key() -> str:
    """Lit WAVE_API_KEY dans .env (dossier courant, sinon dossier parent)."""
    for env_path in (pathlib.Path(".env"), pathlib.Path("..") / ".env"):
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith("WAVE_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("WAVE_API_KEY introuvable dans .env")


def wave_call(url: str, reporttype: int = 3) -> dict:
    """Appelle l'API WAVE et retourne le JSON brut, non modifié."""
    params = {
        "key": _load_key(),
        "url": url,
        "reporttype": reporttype,
        "format": "json",
    }
    resp = requests.get(WAVE_ENDPOINT, params=params, timeout=90)
    resp.raise_for_status()
    data = resp.json()

    if not data.get("status", {}).get("success", False):
        raise RuntimeError(f"Scan WAVE échoué pour {url}: {data.get('status')}")

    return data