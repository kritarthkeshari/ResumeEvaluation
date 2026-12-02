# Deploying ResumeAudit to Render (free tier)

A single Render **Web Service** serves both the API and the frontend (Flask serves
`static/index.html`). No database or extra services needed.

## 1. Push to GitHub
Make sure `.venv/` is **not** committed (it's in `.gitignore`). If it was ever
committed before, untrack it:

```
git rm -r --cached .venv __pycache__ src/__pycache__ src/scoring/__pycache__
git add .
git commit -m "Add Render deployment config"
git push
```

## 2. Create the service on Render
Easiest path — **Blueprint** (uses `render.yaml`):
1. Render Dashboard → **New +** → **Blueprint**.
2. Connect your GitHub repo. Render reads `render.yaml` and fills everything in.
3. Click **Apply**. First build takes a few minutes (installs spaCy + the model).

Manual path (if you skip the blueprint):
- **Environment:** Python 3
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `gunicorn app:app --preload --bind 0.0.0.0:$PORT --timeout 120 --graceful-timeout 30 --backlog 2048`
- **Health check path:** `/`
- Env vars: `PYTHON_VERSION = 3.11.9`, `FLASK_DEBUG = 0`, `WEB_CONCURRENCY = 2`

## 3. Done
Your app is live at `https://<name>.onrender.com`.

## Notes / expectations on the free tier
- **Cold start:** the service sleeps after ~15 min idle; the first request after a
  nap takes ~30–60s to wake (the model also loads on the first `/api/score`).
- **Grammar check is reduced:** Java/LanguageTool isn't installed on free tier, so
  the Syntactical scorer uses its built-in heuristic (the report says so). To get
  the full grammar engine, deploy on a plan where you can add a Java runtime via a
  Dockerfile, or point it at a hosted LanguageTool (note: that sends resume text to
  a third party).
- **Memory:** uses `en_core_web_sm` with a slimmed pipeline (tokenizer + skill/degree
  rules only — NER/parser/tagger dropped) to stay within 512 MB. Accuracy is
  unaffected; this was verified byte-for-byte against the full pipeline.
- **Throughput:** ~5 req/s per worker locally (~2–3 on the free CPU). A burst of
  150–200 requests won't be dropped — it queues (`--backlog 2048`) and drains over
  roughly a minute. For faster burst handling, raise `WEB_CONCURRENCY` on a paid
  plan with more CPU/RAM (free tier: keep it at 1–2 to avoid OOM).
