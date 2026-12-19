# Academic CV — Dr. Nayyar Ahmed Khan

A static academic portfolio with a US-inspired design, JSON-driven content,
PDF/LaTeX exports, and a manual Google Scholar importer.

## Manual Google Scholar update

There are no repository GitHub Actions workflows or scheduled Scholar refreshes.
Run the importer yourself whenever you want to update the research record.

First-time setup, from the repository directory:

```sh
python3 -m venv venv
venv/bin/python -m pip install -r scripts/requirements.txt
```

Fetch the latest publications and citation statistics:

```sh
venv/bin/python scripts/update_research.py
python3 scripts/build_site.py
```

The importer reads your Scholar ID from `data/personal-info.json`. A successful
fetch updates `data/research.json`, including citations, h-index, i10-index,
publications and the last-successful-update date. It preserves curated publisher
links and metadata and validates the result before replacing the saved file.
The packaging command also rebuilds `data/search-index.json`.

Review the changes, then commit and push them through your normal Git workflow.
No commit, push or deployment is performed by the importer itself. Runtime CV
exports use the published JSON data after the updated site is published.

Google may deny requests with HTTP 403, 429 or a CAPTCHA. If that happens, the
importer stops and keeps the previous data. Do not immediately retry. No new
metrics are claimed unless a complete fetch succeeds.

## Publish without a repository Actions workflow

After pushing the workflow deletions, open repository **Settings > Pages** and
select **Deploy from a branch**, branch **main**, folder **/(root)**, then save.
The root `.nojekyll` file tells Pages to serve the static files directly.
GitHub may display its own managed Pages publishing run; this repository no
longer supplies custom workflows or a Scholar schedule.

Pages settings reference:
https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site
