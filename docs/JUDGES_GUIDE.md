# Judges' guide: a 5-minute tour, and how to test with your own inputs

Live demo: https://YOUR_GITHUB_USER.github.io/think-pawsitive/

- Everything runs in your browser.
- No sign-in is needed.
- No payment is ever taken; pledges and Boost Packs are recorded locally.
- **Reset demo** (in the yellow banner) clears your local state.

## 1. Listing Doctor (2 minutes): test with any listing you like

1. Click **Overlooked adult dog**, then **Diagnose listing**.
   - You get a 72% chance of no adoption within 100 days, labelled *high risk*.
   - The fixes are ranked: add photos, add a video, add facts to the description. Each one shows risk points, days and ringgit saved.
   - The waived-fee option is shown separately as a trade-off.
2. **Fresh input:** change anything (for example make it a 2-month-old kitten with 6 photos and a warm description) and diagnose again. Risk should drop sharply.
3. Note what the Doctor *won't* say: it never suggests changing medical status to speed adoption (see the model card for why). Missing vet care appears instead under **Care donors can sponsor**, priced at SPCA Selangor's published rates.
4. Optional:
   - Upload your own photo to see quality hints; the photo never leaves your device.
   - Press **RM10** under Boost Pack, then **Unlock (demo)**, to get the drafted description and a share card.
   - **Publish to Sponsor Match** adds your pet to the donor feed.

## 2. Sponsor Match (1 minute)

Answer about five cards. Skip what you dislike and sponsor what you like (a pledge dialog opens; pick any amount and nothing is charged). The **Your top matches** list re-ranks after every answer, and explains what it thinks you like.

## 3. Paw Points and the Fraud Lab (2 minutes): attack it

1. Vote in a listing duel or write an intro line. **Your points today** shows *verified*.
2. Press **+ Scripted bot**, **+ Click farm (20 accounts)** and **+ Caption ring (human-like)**.
   - Settlement runs automatically: every attacker is *withheld*, and only your verified points are paid from the sponsor pool.
   - Change the pool size to see pro-rata scaling.
3. **Fresh input:** press **Upload events CSV** to upload your own log, or **Load sample CSV** to load `data/sample/sample_events.csv`. Timestamps are shifted to today, keeping their time of day. The columns are:

   ```
   user_id, ts (unix seconds), action, pet_id, shelter_id, dwell_s, caption, device_id, ip, account_age_days
   ```

   `action` is one of `view_pet`, `vote_duel`, `share_card`, `caption_written` or `referral_signup`. Use pet and shelter IDs from the demo (`demo000`–`demo039`, `s1`–`s5`) if you want payouts attributed to the demo shelters.

## 4. Impact tab

This tab shows the money flow, your local demo ledger, the validation tables for each model and the cost-versus-funds table. The same numbers appear in the notebook.

## 5. API (optional, if deployed)

Start the API first (see the README's quick start), or use the deployed URL.

**macOS / Linux:**

```bash
BASE=http://localhost:8000   # or the deployed URL

# Listing Doctor on any listing (unknown fields fall back to defaults)
curl -s -X POST $BASE/api/listing/diagnose -H 'content-type: application/json' -d '{
  "Type": 2, "Name": "Kopi", "Age": 4, "Breed1": 266, "Gender": 1, "Color1": 2,
  "Vaccinated": 2, "Dewormed": 1, "Sterilized": 2, "PhotoAmt": 2, "Fee": 0,
  "Description": "Kopi is a curious kitten who purrs non-stop.", "RescuerListings": 1}' | python -m json.tool

# Score any event log
curl -s -X POST $BASE/api/fraud/score -H 'content-type: application/json' \
  -d '{"events":[{"user_id":"u1","ts":1766000000,"action":"share_card","pet_id":"demo001"},
                 {"user_id":"u1","ts":1766000004,"action":"share_card","pet_id":"demo002"}]}'
```

**Windows PowerShell.** In Windows PowerShell, `curl` is an alias for `Invoke-WebRequest` and does not accept the flags above, so these examples use `Invoke-RestMethod`:

```powershell
$base = "http://localhost:8000"   # or the deployed URL

# Listing Doctor on any listing (unknown fields fall back to defaults)
$listing = @{
  Type = 2; Name = "Kopi"; Age = 4; Breed1 = 266; Gender = 1; Color1 = 2
  Vaccinated = 2; Dewormed = 1; Sterilized = 2; PhotoAmt = 2; Fee = 0
  Description = "Kopi is a curious kitten who purrs non-stop."; RescuerListings = 1
}
Invoke-RestMethod -Method Post -Uri "$base/api/listing/diagnose" -ContentType "application/json" `
  -Body ($listing | ConvertTo-Json) | ConvertTo-Json -Depth 6

# Score any event log
$log = @{ events = @(
  @{ user_id = "u1"; ts = 1766000000; action = "share_card"; pet_id = "demo001" },
  @{ user_id = "u1"; ts = 1766000004; action = "share_card"; pet_id = "demo002" }
) }
(Invoke-RestMethod -Method Post -Uri "$base/api/fraud/score" -ContentType "application/json" `
  -Body ($log | ConvertTo-Json -Depth 4)).user_days | Format-Table
```

The backtick (`` ` ``) at the end of a line continues the command on the next line in PowerShell, like `\` in bash.

## 6. Reproduce the numbers

**macOS / Linux:**

```bash
python -m pip install -r requirements-dev.txt
npm install --prefix tests/js
PAWSITIVE_DATA=/path/to/train.csv python scripts/train_all.py
python -m pytest -q
```

**Windows PowerShell:**

```powershell
python -m pip install -r requirements-dev.txt
npm.cmd install --prefix tests/js
$env:PAWSITIVE_DATA = "C:\path\to\train.csv"
python scripts\train_all.py
python -m pytest -q
```

Or open `notebooks/pawsitive_end_to_end.ipynb` on Kaggle with the competition data attached and press **Run all** (about 5 minutes on CPU).
