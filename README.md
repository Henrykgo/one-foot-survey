# One-foot jumper survey: results page

**Live:** https://henrykgo.github.io/one-foot-survey/

An interactive scatter page of the survey results. Each jumper is a dot, and the
ones who ticked "OK to feature my numbers by name" link to their Instagram.

```
build-survey-form.gs            builds the Google Form (already done)
scripts/make_fake_responses.py  makes sample answers for testing
scripts/build_data.py           responses CSV -> docs/data.json (privacy-cleaned)
docs/index.html                 the page
docs/data.json                  the only data that is published
data/                           raw CSV exports (git-ignored, never publish these)
```

## Add new answers (one step)

1. In the responses Google Sheet: **File → Download → Comma-separated values (.csv)**.
   Leave it in Downloads, or drop it in the `new-csv` folder.
2. Double-click **Update site.command** in this folder.
3. It shows how many responses are new and lists any new named jumpers. Type `y` to publish.

The newest CSV wins, and the whole sheet is rebuilt each time, so edits and deletions in
the sheet carry over too. Only handles with "feature my numbers by name" ticked are kept.
Timestamps, the free-text answers and "OK to contact me" are dropped. Raw CSVs never
leave your computer.

From a terminal it's `python3 scripts/update_site.py` (add a file path to pick a
specific CSV, or `--no-publish` to just rebuild).

## Preview locally

```bash
python3 -m http.server 8765 --directory docs
```

Then open http://localhost:8765. Opening `index.html` by double-clicking won't
load the data, so use the command above.

## Publish free on GitHub Pages

One-time setup:

1. Create a free account at github.com, then click **New repository** and name it
   e.g. `one-foot-survey` (Public).
2. In this folder:

   ```bash
   git init && git add . && git commit -m "Survey results page"
   ```

   ```bash
   git branch -M main && git remote add origin https://github.com/YOUR-NAME/one-foot-survey.git && git push -u origin main
   ```

3. In the repo on GitHub, go to **Settings → Pages**. Under *Build and deployment*, choose
   **Deploy from a branch**, pick `main` and `/docs`, then click Save.
4. After about a minute the page is live at `https://YOUR-NAME.github.io/one-foot-survey/`.

Each update after that:

```bash
git add docs/data.json && git commit -m "Update results" && git push
```

## Add yourself + story images

Visitors can tap **★ Add yourself** to put a star at their own numbers on every
view and see where they stand. Those numbers stay in their own browser
(`localStorage`). They're never sent anywhere and never appear in the survey data.

**Share to story** makes a 1080×1920 image of the current view, with their star
and percentile if they added themselves. To print your Instagram handle on it, set
this line near the end of `docs/index.html`:

```js
const OWNER_HANDLE = "yourname";
```

## Handy links for stories and videos

Each view has its own link, so you can point people straight at one:

- `…/#view=squat`: one-foot vertical vs back squat ÷ body weight
- `…/#view=two`: one-foot vs two-foot vertical, with a "same height" line
- `…/#view=bmi&color=sex`
- `…/#view=custom&x=clean&y=squat`: any two measures
