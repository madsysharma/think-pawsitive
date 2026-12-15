# Submission checklist (deadline: 28 February 2027, 11:59 PM UTC)

The key dates are listed on PetFinder.my's competition page:

- **21 February 2027:** entry and team-merger deadline. You must join the competition by then.
- **28 February 2027:** final submission.
- **30 April 2027:** winners announced (possibly May 2027).

Before relying on them, check these dates and the full rules on the Kaggle competition page.

## 1. Accounts and placeholders (10 minutes)

- [ ] Join the competition on Kaggle and accept the rules.
- [ ] Replace the placeholders across the repository. This command is the same in PowerShell and bash; run it from the project folder. Leave out `--kaggle` or `--video` until you have them, and run it again later to fill those in. Add `--dry-run` first if you want to see which files would change.

  ```
  python scripts/fill_placeholders.py --github madsysharma --kaggle <kaggle-user> --video <youtube-id>
  ```

  It replaces `YOUR_GITHUB_USER`, `YOUR_KAGGLE_USER` and `YOUR_VIDEO_ID` in the README, Writeup, judges' guide and notebook. It keeps files as UTF-8 and leaves line endings unchanged; avoid PowerShell's `Set-Content` for this job, because in Windows PowerShell it re-encodes files and would damage characters such as `→` and `≈`.

## 2. Code and live system (15 minutes)

- [ ] Create a **public** GitHub repository named `think-pawsitive` and push the project. On Windows, commit the included `.gitattributes`: it keeps `scripts/get_data.sh` with Unix line endings, so the GitHub Actions workflows and Git Bash can run it.
- [ ] Set **Settings → Pages → Source: GitHub Actions** and wait for the `deploy-site` workflow to finish.
- [ ] Open `https://<github-user>.github.io/think-pawsitive/` in a private window and follow `docs/JUDGES_GUIDE.md` end to end.
- [ ] Check that the `tests` workflow passes on GitHub.

## 3. Public Kaggle notebook (20 minutes)

- [ ] Build the code zip for Kaggle (same command in PowerShell and bash):

  ```
  python scripts/make_kaggle_code_zip.py
  ```

  This writes `pawsitive-code.zip`, which holds only the `pawsitive/` package and two small label files. It never includes downloaded competition data such as `data/train.csv`, which matters because the dataset will be public.
- [ ] In Kaggle, open **Datasets → New Dataset**, upload `pawsitive-code.zip`, name the dataset `pawsitive-code` and make it **Public**. Alternatively, turn on Internet in the notebook so the setup cell can `git clone` the GitHub repository instead.
- [ ] Create a notebook from `notebooks/pawsitive_end_to_end.ipynb` (**File → Import notebook**).
- [ ] Attach the **competition's starter data** and the `pawsitive-code` dataset.
- [ ] Press **Run all** (about 5 minutes on CPU). Confirm the numbers match the Writeup; if the starter data differs from the 2019 table, update the Writeup's numbers from the notebook output.
- [ ] Use **Save version → Save & Run All**, then make the notebook **Public**.

## 4. Video (60–90 minutes)

- [ ] Record following `docs/VIDEO_SCRIPT.md`. It must be **3 minutes or less**.
- [ ] Upload to YouTube (public or unlisted) and copy the link.

## 5. Kaggle Writeup (20 minutes)

- [ ] On the competition page, open **Writeups → New Writeup**.
- [ ] Paste `WRITEUP.md` (1,298 words, under the 1,500 limit). Kaggle Writeups render Markdown tables.
- [ ] Add to the media gallery:
  - **Cover image:** `media/cover.png`.
  - **Screenshots:** `media/screenshot_*.png`.
  - **Video:** the YouTube link.
- [ ] Attach these project links: the live demo URL, the public Kaggle notebook and the GitHub repository.
- [ ] Category award. A team can win one Main Track prize plus one Category award. If the form asks you to choose:
  - **Budget Deployment** is the strongest fit (static hosting, in-browser ONNX, RM0 cost).
  - **Community Engagement** (Paw Points with bot filtering) is a strong second.
- [ ] Submit. The Writeup can be edited until the deadline.

## 6. Final checks

- [ ] The live site works in Chrome, Safari and Firefox, and on a phone.
- [ ] No real PetFinder.my site was scraped or queried. The demo uses synthetic pets.
- [ ] Every number in the Writeup appears in the public notebook's output.
- [ ] The repository has a license (Apache-2.0) and the README explains how to run everything.
