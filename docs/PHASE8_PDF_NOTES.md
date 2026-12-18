# Phase 8 : ce que l'image Docker doit contenir pour l'export PDF

`api/app/report/pdf_export.py` (`export_pdf`) génère les PDF avec Chromium
headless via Playwright (version synchrone). L'image Docker de production doit donc contenir :

## 1. Chromium et ses bibliothèques système

Dans le Dockerfile de l'API, après `pip install -r requirements.txt` :

```dockerfile
RUN python -m playwright install --with-deps chromium
```

(Ou partir de l'image `mcr.microsoft.com/playwright/python`, dans la même version
que le paquet `playwright` de `requirements.txt`.)

## 2. La police Noto Sans Arabic

Sans elle, l'arabe retombe sur DejaVu Sans / Arial (lisible, mais pas la police prévue) :

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-noto-core fonts-noto-mono \
    && rm -rf /var/lib/apt/lists/*
```

## 3. Mémoire partagée

Chromium peut planter sur des pages longues avec `/dev/shm` trop petit.
Dans `docker-compose.yml`, pour le service de l'API : `shm_size: "1gb"`.

## 4. Ce qu'il ne faut pas oublier côté code

- `export_pdf` est **synchrone** : l'appeler depuis une fonction `def`
  ou avec `run_in_threadpool`, jamais directement dans un `async def`.
- Le PDF ne fait **aucune requête réseau** (tout `http(s)` est annulé) :
  aucun accès sortant n'est nécessaire pour cette fonction.

## 5. Vérification après build

```
docker compose run --rm <service-api> python -m app.report.check_pdf
```

Ouvrir `report_ar.pdf` : le texte arabe doit être en Noto Sans Arabic
(pas de carrés vides), et le code doit rester à gauche.