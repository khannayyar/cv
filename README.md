# Academic CV — Dr. Nayyar Ahmed Khan

A static, responsive academic portfolio with a shared US-inspired navy, blue, red, white and cool grey design, JSON-driven CV content, PDF/LaTeX exports, and a Google Scholar importer.

## Scholar refresh: local Mac to GitHub

Regular Scholar requests now run on your Mac rather than GitHub's hosted network:

1. macOS starts a daily eligibility check at 08:37 **in the Mac's local timezone**.
2. A private automation checkout receives the latest `main` branch.
3. The importer refreshes only when 15 days have elapsed since a successful update.
4. It validates publications and citation metrics, preserving the old data on errors.
5. It commits only `data/research.json` and pushes to GitHub.
6. The existing push-triggered Pages workflow rebuilds and deploys the website.

No paid API, alternate citation provider, proxy or CAPTCHA bypass is involved.
Google must still permit requests from your Mac's network. If it returns 403/429,
the job stops and waits for the next daily check. Your Mac must be available and
you must be logged in; a sleeping/offline Mac is not an always-on hosted service.
No GitHub self-hosted runner is required. The old GitHub Scholar schedule has been
removed; its workflow remains available as a manual fallback.

### One-time setup on your Mac

First commit and push these workflow/script changes so the automation checkout
can obtain them. The default remote is `https://github.com/khannayyar/cv.git`.
Publishing requires your Mac's existing Git credential helper to provide GitHub
write access without opening a login prompt. VS Code being signed in alone may
not provide credentials to a background job. The scripts do not create accounts,
store passwords or ask you to put tokens into files. If authentication fails,
configure your normal Git credential helper before enabling unattended runs.

If you already use SSH, pass `--remote git@github.com:khannayyar/cv.git` to the
installer. Its SSH key must be available noninteractively to your scheduled
session. Use your own GitHub identity with write access to this repository.

Preview the configuration without installing anything:

```sh
cd /Users/aatce/Desktop/cv
python3 scripts/install_local_scholar.py
```

Install the virtual environment and daily job:

```sh
python3 scripts/install_local_scholar.py --install
```

Installation enables future scheduled checks and pushes but does not immediately
request Scholar. To run the first eligibility check after setup:

```sh
launchctl kickstart "gui/$(id -u)/com.khannayyar.cv-scholar"
```

Check these local files for its result:

- `~/Library/Application Support/CVScholar/refresh.log`
- `~/Library/Application Support/CVScholar/refresh-errors.log`
- `~/Library/Application Support/CVScholar/checkout` (automation-owned Git checkout)

Do not edit that checkout manually during normal operation. Your IDE checkout is
separate and remains untouched. Leave this source repository at the installed
path, or rerun the installer after moving it. Reinstall if importer dependencies
change. Commits are explicitly labelled `CV Scholar Automation`, using
`khannayyar@users.noreply.github.com`, rather than inheriting another Git identity.

If a push fails, its commit remains in the managed checkout. The next run fetches
and rebases against the latest remote branch, then retries that pending push
before considering a Scholar request. A conflict or unexpected uncommitted file
stops the run for review; it never force-pushes or discards your edits. If branch
protection prevents direct pushes, use your repository's approved PR process.

### Disable the Mac schedule

```sh
launchctl bootout "gui/$(id -u)/com.khannayyar.cv-scholar"
rm "$HOME/Library/LaunchAgents/com.khannayyar.cv-scholar.plist"
```

The checkout and logs are retained. Removing a calendar job does not affect the
published website or its saved research data.

### Manual GitHub fallback

`Update Google Scholar profile` can still be run manually in Actions. It uses
`SCHOLAR_ID` from repository variables/secrets or the public profile link in the
JSON data. An optional `SCHOLAR_RUNNER` variable selects an already-registered
trusted self-hosted runner; otherwise it uses `ubuntu-latest`. Manual traffic
blocks remain failures with an explicit summary. A runner variable cannot create
a runner or remove Google's network restriction.
