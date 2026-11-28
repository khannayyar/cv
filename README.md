# Academic CV — Dr. Nayyar Ahmed Khan

A static, responsive academic portfolio with a shared US-inspired navy, blue, red, white and cool grey design, JSON-driven CV content, PDF/LaTeX exports, and a Google Scholar importer.

## Scholar refresh workflow

The daily schedule checks eligibility at 05:37 UTC and requests Scholar data only
when 15 days have elapsed since the last successful refresh. A manual run forces
a request. `SCHOLAR_ID` can be a repository variable or secret; otherwise the
importer uses the Scholar link in `data/personal-info.json`.

Google sometimes blocks GitHub-hosted networks with HTTP 403, HTTP 429 or a
CAPTCHA. A workflow cannot remove that restriction. Scheduled access blocks now
produce a warning and an explicit **Blocked; no refresh occurred** run summary.
They do not change metrics, publications or `lastUpdated`, commit data, or trigger
a deployment. Subsequent scheduled checks remain eligible. Manual access blocks
still fail visibly. Invalid responses and other importer errors remain failures,
even on scheduled runs. A green scheduled run with a warning is not a successful
Scholar data refresh: check its summary and saved profile date.

### Options when Google blocks the hosted runner

- Keep the existing snapshot and allow the next scheduled check. Repeated manual
  retries do not resolve a network traffic block.
- Run the importer locally from a network Google permits:

  ```sh
  python3 -m pip install -r scripts/requirements.txt
  python3 scripts/update_research.py --dry-run
  python3 scripts/update_research.py
  ```

  Run the second command only once to check access. If blocked, stop rather than
  immediately retrying. After a successful refresh, review `data/research.json`,
  commit it and push; the push deployment rebuilds the website search index.
- For unattended refreshes, register a trusted, online Linux self-hosted GitHub
  Actions runner on a network that permits Scholar. Add a unique runner label
  such as `scholar-refresh-linux`. In repository **Settings > Secrets and variables
  > Actions > Variables**, set `SCHOLAR_RUNNER` to that label. It must refer to a
  runner you have already registered; the variable alone does not create one.
  The runner needs the tools required by checkout/setup-python and network access.
  Keeping it offline leaves the job queued. Remove the variable to return to
  `ubuntu-latest`. This does not guarantee Google will permit the other network.

No paid scraping API, proxy, CAPTCHA bypass or alternative citation provider is
configured. Other providers' metrics are not substituted for Google Scholar.
