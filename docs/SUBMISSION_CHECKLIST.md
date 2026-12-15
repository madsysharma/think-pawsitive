# Submission checklist (deadline: 28 February 2027, 11:59 PM UTC)

The key dates are listed on PetFinder.my's competition page:

- **21 February 2027:** entry and team-merger deadline. You must join the competition by then.
- **28 February 2027:** final submission.
- **30 April 2027:** winners announced (possibly May 2027).

Before relying on them, check these dates and the full rules on the Kaggle competition page.

## 1. Accounts and placeholders (10 minutes)

- [ ] Join the competition on Kaggle and accept the rules.
- [ ] Replace the placeholders across the repository:

  ```bash
  grep -rl "YOUR_GITHUB_USER\|YOUR_KAGGLE_USER\|YOUR_VIDEO_ID" --exclude-dir=node_modules . | \
    xargs sed -i 's/YOUR_GITHUB_USER/<github-user>/g; s/YOUR_KAGGLE_USER/<kaggle-user>/g; s/YOUR_VIDEO_ID/<id>/g'
  ```

## 2. Code and live system (15 minutes)

- [ ] Create a **public** GitHub repository named `pawsitive` and push the project.
- [ ] Set **Settings → Pages → Source: GitHub Actions** and wait for the `deploy-site` workflow to finish.
- [ ] Open `https://<github-user>.github.io/pawsitive/` in a private window and follow `docs/JUDGES_GUIDE.md` end to end.
- [ ] Check that the `tests` workflow passes on GitHub.

## 3. Public Kaggle notebook (20 minutes)

- [ ] In Kaggle, create **Datasets → New dataset → `pawsitive-code`**, uploading the repository as a zip. Skip `node_modules`; the notebook only needs the `pawsitive/` package. Alternatively, turn on Internet in the notebook so the setup cell can `git clone` the repository.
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
