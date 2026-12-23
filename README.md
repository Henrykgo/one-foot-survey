# One-foot jumper survey: results page

**Live:** https://henrykgo.github.io/one-foot-survey/

An interactive scatter page of the survey results. Each jumper is a dot, and the
ones who ticked "OK to feature my numbers by name" link to their Instagram.

```
build-survey-form.gs            builds the Google Form (already done)
scripts/make_fake_responses.py  makes sample answers for testing
scripts/build_data.py           responses CSV -> docs/data.json (privacy-cleaned)
docs/index.html                 the page
docs/d3.min.js                  the chart library (D3 7.9.0), served from the site itself
docs/og.jpg                     the picture shown when the link is shared
docs/icon.svg, icon.png         the tab and home screen icon
docs/data.json                  the only data that is published (built locally, not committed)
data/                           raw CSV exports + removals.txt (git-ignored, never publish these)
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

**Someone answered a second time** (same Instagram handle)? Update site shows what changed
and asks `Use the new answer? [y/N]`. Say `y` if it looks like them (DM them if unsure);
Enter keeps their earlier answer. Your choices are saved in `data/updates.txt` (on your
computer only), so it asks once per answer. That's also how named jumpers update or add
lifts: they just take the survey again.

**Personal links:** `https://henrykgo.github.io/one-foot-survey/#j=theirhandle` opens with
that jumper highlighted and their card open. DM it to them; their card also has a
"Share your dot" button.

From a terminal it's `python3 scripts/update_site.py` (add a file path to pick a
specific CSV, or `--no-publish` to just rebuild).

## Preview locally

```bash
python3 -m http.server 8765 --directory docs
```

Then open http://localhost:8765. Opening `index.html` by double-clicking won't
load the data, so use the command above.

## Someone wants to be taken off

The page footer and every named jumper's card say "DM @henrykgo to be taken off".
When someone asks:

1. Add them to `data/removals.txt` (it stays on your computer):
   - `@theirhandle` removes their name and link; their numbers stay as an anonymous dot.
   - `@theirhandle delete` leaves their whole answer out.
2. Double-click **Update site.command** and type `y`. It lists them under "Taken off the page".
3. Clear the old versions. GitHub keeps every earlier publish, and anyone with its ID can
   still open it, so the page alone isn't enough:
   - On GitHub, open the repo's **Settings → General → Delete this repository**.
   - Create a new, empty, public repo with the same name (`one-foot-survey`).
   - In this folder run `git push -u origin main`, then `git fetch --prune origin`,
     then double-click **Update site.command** and type `y`.
   - In the new repo's **Settings → Pages**, choose the `gh-pages` branch. The address stays the same.
4. Reply to them once it's live. If they want their numbers gone too, also delete their row
   in the Google Sheet.

Act within a few days (EU rules allow at most a month). The entry stays in `removals.txt`,
so they stay off even when you download a fresh CSV.

## How publishing works

GitHub Pages serves the `gh-pages` branch, which holds only the page, its data and the files it
needs (the `PUBLISH` list in `scripts/update_site.py`) in a single commit with no history. Each
update replaces that commit, but GitHub keeps the replaced ones and they can still be opened by
their ID (see "Someone wants to be taken off"). `docs/data.json` is never committed to `main`.
To publish a change to `docs/index.html`, run the updater the same way.

## Add yourself + story images

Visitors can tap **★ Add yourself** to put a star at their own numbers on every
view and see where they stand. Those numbers stay in their own browser
(`localStorage`). They're never sent anywhere and never appear in the survey data.

**Share to story** makes a 1080×1920 image of the current view, with their star
and percentile if they added themselves, plus "Survey by @henrykgo" (`OWNER_HANDLE`
near the end of `docs/index.html`).

## Handy links for stories and videos

Each view has its own link, so you can point people straight at one:

- `…/#view=squat`: one-foot vertical vs back squat ÷ body weight
- `…/#view=two`: one-foot vs two-foot vertical, with a "same height" line
- `…/#view=bmi&color=sex`
- `…/#view=custom&x=clean&y=squat`: any two measures
