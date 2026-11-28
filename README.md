# Academic CV — Dr. Nayyar Ahmed Khan

A static, responsive academic portfolio with a shared US-inspired navy, blue, red, white and cool grey design, JSON-driven CV content, PDF/LaTeX exports, and a Google Scholar importer.

## Automatic Scholar refresh on GitHub

The entire process runs in GitHub Actions; no Mac scheduler or self-hosted runner
is required.

1. A weekly scheduled check runs on Sunday at 05:37 UTC (08:37 Riyadh; GitHub may delay it).
2. The importer requests Google Scholar data when 15 days have elapsed since the
   last successful refresh. Manual runs force a refresh.
3. A validated update is committed to `data/research.json` by `github-actions[bot]`.
4. The same run calls the Pages deployment workflow, rebuilding the public search
   index and publishing the updated website. It does not rely on a bot commit
   starting a second push workflow.

Commit and push the workflow to the repository's default branch. Ensure Actions
and GitHub Pages are enabled and repository rules allow the workflow to push.
`SCHOLAR_ID` can be supplied as an Actions repository variable or secret; otherwise
the importer uses the Scholar profile URL in `data/personal-info.json`.

Google may deny GitHub-hosted networks with HTTP 403, 429 or a CAPTCHA. Scheduled
blocks appear as warnings with an explicit run summary: no refresh occurred, and
the saved data and successful-update date remain unchanged. The next weekly check
can try again. Other errors still fail, and manual blocks remain failures.
No workflow configuration can guarantee Google will accept the requests. No paid
API, proxy, CAPTCHA bypass or substitute citation source is configured.
