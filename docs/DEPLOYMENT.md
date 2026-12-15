# Deployment

The website is the folder `web/`. It needs no build step and no server code, so any static host works. The judges need a link that stays up through judging (until at least May 2027), and the options below cost nothing.

## Option A: GitHub Pages (recommended; free, always on)

1. Create a public GitHub repository named `think-pawsitive` and push this project to it.
2. In the repository, open **Settings → Pages** and set **Source** to **GitHub Actions**.
3. Push to `main`. The workflow `.github/workflows/pages.yml` publishes `web/` to `https://<your-user>.github.io/think-pawsitive/`.
4. Open the link and check that the four tabs load. The first visit downloads about 5.5 MB (3.6 MB of it is the WebAssembly runtime); later visits use the cache.

## Option B: Cloudflare Pages (free; static requests are free and unlimited)

1. In Cloudflare, open **Workers & Pages → Create → Pages → Upload assets** (or connect the GitHub repository).
2. Set the output directory to `web`. There is no build command.
3. `web/_headers` sets cache rules for the models and the runtime.

## Option C: Hugging Face static Space (free)

Create a Space with the **Static** SDK and upload the contents of `web/` to its root. Static Spaces are free. Docker or Gradio Spaces that run on compute now need a paid plan, so the API is not hosted there by default.

## Optional: the API (ledger, settlement, server-side scoring)

The demo does not need the API: the Fraud Lab runs the same pipeline in the browser. Deploy the API when you want real accounts and payouts, or to let judges call `/api/...` endpoints.

**Local, macOS / Linux:**

```bash
python -m pip install -r requirements.txt
PAWSITIVE_ADMIN_TOKEN=choose-a-secret PAWSITIVE_IP_SALT=choose-another \
  python -m uvicorn pawsitive.api:app --port 8000
```

**Local, Windows PowerShell** (variables first, one per line; they last until you close the window):

```powershell
python -m pip install -r requirements.txt
$env:PAWSITIVE_ADMIN_TOKEN = "choose-a-secret"
$env:PAWSITIVE_IP_SALT = "choose-another"
python -m uvicorn pawsitive.api:app --port 8000
```

**Container** (Cloud Run, Fly.io, Render, any VPS, or Docker Desktop on Windows). The commands are the same in bash and PowerShell when written on one line:

```bash
docker build -t think-pawsitive .
docker run -p 7860:7860 -e PAWSITIVE_ADMIN_TOKEN=choose-a-secret -e PAWSITIVE_IP_SALT=choose-another think-pawsitive
```

| Variable | Purpose | Default |
|---|---|---|
| `PAWSITIVE_ADMIN_TOKEN` | protects `/api/settle` and `/api/review-queue` (sent as the `X-Admin-Token` header) | empty, which keeps admin endpoints closed |
| `PAWSITIVE_IP_SALT` | salt for hashing network prefixes; never store raw IPs | `change-me`, which **you must change** |
| `PAWSITIVE_DB` | SQLite file for the ledger | in-memory (not persisted) |
| `PAWSITIVE_DATA` | path to the listing table for training | auto-detect |
| `PAWSITIVE_OUTPUT_DIR` | where training writes `models/` and `web/models/` | the repository |

**Settlement schedule.** Call `POST /api/settle?day=<unix_day>&sponsor_pool_rm=<amount>` once a day with the admin header, for example from a cron job, a GitHub Actions schedule or Windows Task Scheduler. `<unix_day>` is the number of whole days since 1 January 1970 (UTC).

```bash
# macOS / Linux: settle today with a RM50 sponsor pool
DAY=$(( $(date -u +%s) / 86400 ))
curl -s -X POST "http://localhost:8000/api/settle?day=$DAY&sponsor_pool_rm=50" -H "X-Admin-Token: $PAWSITIVE_ADMIN_TOKEN"
```

```powershell
# Windows PowerShell: settle today with a RM50 sponsor pool
$day = [math]::Floor([DateTimeOffset]::UtcNow.ToUnixTimeSeconds() / 86400)
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/settle?day=$day&sponsor_pool_rm=50" `
  -Headers @{ "X-Admin-Token" = $env:PAWSITIVE_ADMIN_TOKEN }
```

**At scale.** The same ledger logic ports to a Cloudflare Worker with D1 (SQLite) in about 200 lines. Free-tier limits are 100,000 requests per day and 5 GB of storage; `docs/BUSINESS_MODEL.md` has the cost table.

## Keeping the demo alive through judging

- GitHub Pages and Cloudflare Pages do not sleep.
- Don't rename the repository after submitting, because the link would break.
- If you change the models, rerun `python scripts/train_all.py` and `python -m pytest -q` before pushing (on Windows: `python scripts\train_all.py`, or `.\tasks.ps1 train` then `.\tasks.ps1 test`). The parity tests catch any mismatch between Python and the browser.
