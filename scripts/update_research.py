"""Refresh the saved Scholar profile, preserving the last good snapshot on failure."""
import argparse
import html
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'data' / 'research.json'
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; AcademicProfileUpdate/1.0)'}



class ScholarAccessBlocked(ValueError):
    """Scholar denied this network; saved data must remain untouched."""


def report_outcome(status, data, detail=''):
    """Make skipped and blocked runs explicit without changing the success clock."""
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    output = os.environ.get('GITHUB_OUTPUT')
    try:
        if output:
            with open(output, 'a', encoding='utf-8') as stream:
                stream.write(f'result={status}\n')
        if summary:
            labels = {'updated':'Updated successfully', 'skipped':'Not due yet',
                      'blocked':'Blocked by Google Scholar; no refresh occurred',
                      'failed':'Refresh failed; saved data preserved', 'dry-run':'Validation only; no files changed'}
            with open(summary, 'a', encoding='utf-8') as stream:
                stream.write('## Google Scholar refresh\n\n')
                stream.write(f"**Result:** {labels[status]}\n\n")
                stream.write(f"**Saved profile date:** {html.escape(str(data.get('lastUpdated', 'Unknown')))}\n\n")
                if detail:
                    stream.write(html.escape(detail) + '\n\n')
                if status == 'blocked':
                    stream.write('Citation metrics and publications were not updated. The last successful date is unchanged. '
                                 'A scheduled run will check again; immediate manual retries do not resolve a traffic block. '
                                 'For another network, use a configured self-hosted runner or run the importer locally.\n')
    except OSError as exc:
        print(f'Could not write Actions diagnostics: {exc}', file=sys.stderr)


def utc_now():
    return datetime.now(timezone.utc)


def is_due(data, days=15, now=None):
    """Use successful updates as the clock; failed attempts do not postpone retries."""
    try:
        last = datetime.fromisoformat(data.get('lastUpdated', '')).date()
    except (ValueError, TypeError):
        return True
    return ((now or utc_now()).date() - last).days >= days


def scholar_id_from_profile():
    info = json.loads((ROOT / 'data' / 'personal-info.json').read_text())
    profile = info.get('socialMedia', {}).get('googleScholar', '')
    return parse_qs(urlparse(profile).query).get('user', [''])[0]


def integer(text):
    value = str(text).strip().replace(',', '').replace('\u00a0', '').rstrip('*')
    if not value:
        return 0
    if not value.isdigit():
        raise ValueError(f'Invalid citation metric: {text!r}')
    return int(value)


def get_page(session, scholar_id, offset=0, page_size=100):
    """Bounded retries for transient server errors; never retry traffic blocks."""
    for attempt in range(3):
        try:
            response = session.get('https://scholar.google.com/citations',
                                   params={'user': scholar_id, 'hl': 'en', 'cstart': offset, 'pagesize': page_size},
                                   headers=HEADERS, timeout=(10, 30))
            final_url = getattr(response, 'url', '')
            if response.status_code == 429 or (isinstance(final_url, str) and urlparse(final_url).path.startswith('/sorry/')):
                raise ScholarAccessBlocked('Google Scholar rate-limited or challenged this network (HTTP 429 / traffic-block page). No further requests will be made in this run. Keep the saved data and try later from a permitted network; repeated manual runs will not resolve the block.')
            if response.status_code == 403:
                raise ScholarAccessBlocked('Google Scholar blocked this runner (HTTP 403). The profile ID is configured, but this network is denied access. Run the importer on an allowed network. Existing data is unchanged.')
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            if soup.select_one('#gs_captcha_ccl, form[action*="sorry"], #captcha') or 'unusual traffic' in soup.get_text(' ', strip=True).lower():
                raise ScholarAccessBlocked('Google Scholar returned a CAPTCHA/traffic block. Existing data is unchanged.')
            if not soup.select_one('#gsc_a_b') or not soup.select_one('#gsc_prf_in'):
                raise ValueError('Scholar returned an unrecognized or incomplete profile page.')
            return soup
        except (requests.Timeout, requests.ConnectionError, requests.HTTPError) as exc:
            if isinstance(exc, requests.HTTPError) and exc.response.status_code not in (500, 502, 503, 504):
                raise
            if attempt == 2:
                raise
            time.sleep(5 * (2 ** attempt))
    raise RuntimeError('Scholar request failed')


def parse_metrics(soup):
    stats = soup.select('#gsc_rsb_st td.gsc_rsb_std')
    if len(stats) < 6:
        raise ValueError('Scholar citation metrics are missing; refusing to save zeros.')
    return dict(zip(('totalCitations', 'hIndex', 'i10Index'), (integer(stats[i].get_text()) for i in (0, 2, 4))))


def parse_publications(soup):
    publications = []
    for row in soup.select('#gsc_a_b tr.gsc_a_tr'):
        title = row.select_one('a.gsc_a_at')
        if title is None or not title.get_text(strip=True) or not title.get('href'):
            raise ValueError('Incomplete publication row; refusing a partial update.')
        venue = row.select('div.gs_gray')
        if len(venue) < 2:
            raise ValueError('Publication authors or venue are missing.')
        link = urljoin('https://scholar.google.com', title['href'])
        year = row.select_one('.gsc_a_y .gsc_a_h')
        citation = row.select_one('a.gsc_a_ac')
        publications.append({'title': title.get_text(strip=True), 'authors': venue[0].get_text(strip=True),
                             'journal': venue[1].get_text(strip=True), 'year': year.get_text(strip=True) if year else '',
                             'citations': integer(citation.get_text() if citation else ''), 'link': link, 'url': link})
    return publications


def publication_key(publication):
    link = publication.get('link') or publication.get('url', '')
    identifier = parse_qs(urlparse(link).query).get('citation_for_view', [''])[0]
    return identifier or publication.get('title', '').strip().casefold()


def fetch_research(scholar_id, previous=None, page_size=100, max_pubs=2000):
    previous = previous or {}
    known = {publication_key(p): p for p in previous.get('publications', [])}
    publications, seen = [], set()
    with requests.Session() as session:
        soup = get_page(session, scholar_id, page_size=page_size)
        metrics = parse_metrics(soup)
        offset = 0
        while True:
            batch = parse_publications(soup)
            for pub in batch:
                key = publication_key(pub)
                if key in seen:
                    raise ValueError('Scholar repeated publications during pagination; update may be incomplete.')
                seen.add(key)
                # Keep curated abstracts, DOI URLs and other metadata while refreshing Scholar fields.
                old = known.get(key, {})
                merged = {**old, **pub}
                if old.get('url') and 'scholar.google.' not in old['url']:
                    merged['url'] = old['url']
                publications.append(merged)
            next_button = soup.select_one('#gsc_bpf_more')
            if next_button is None:
                raise ValueError('Scholar pagination control missing; cannot verify completeness.')
            if next_button.has_attr('disabled'):
                break
            if not batch or len(publications) >= max_pubs:
                raise ValueError('Pagination stalled or exceeded the safety limit; refusing a truncated update.')
            offset += len(batch)
            time.sleep(3)
            soup = get_page(session, scholar_id, offset=offset, page_size=page_size)
    if not publications:
        raise ValueError('Scholar returned no publications; keeping the saved profile.')
    old_count = len(previous.get('publications', []))
    if old_count and len(publications) < old_count * 0.8:
        raise ValueError('Publication count fell by more than 20%; review the profile before replacing saved data.')
    return {**previous, 'lastUpdated': utc_now().date().isoformat(), **metrics, 'publications': publications}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--if-due', action='store_true', help='Fetch only if 15 days have elapsed since success')
    parser.add_argument('--dry-run', action='store_true', help='Fetch and validate without changing any files')
    parser.add_argument('--skip-blocked', action='store_true', help='Report known Scholar access blocks without failing scheduled runs; does not update saved data')
    args = parser.parse_args(argv)
    previous = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else {}
    if args.if_due and not is_due(previous):
        print('Last successful update is less than 15 days old; no Scholar request needed.')
        report_outcome('skipped', previous)
        return 0
    scholar_id = os.environ.get('SCHOLAR_ID', '').strip() or scholar_id_from_profile()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', scholar_id):
        print('ERROR: Set SCHOLAR_ID or a valid Google Scholar profile in data/personal-info.json.', file=sys.stderr)
        report_outcome('failed', previous, 'SCHOLAR_ID is missing or invalid.')
        return 1
    try:
        print('Using direct Google Scholar access.')
        result = fetch_research(scholar_id, previous)
        if args.dry_run or os.environ.get('DRY_RUN', '').lower() in ('1', 'true', 'yes'):
            print(f"Validated {len(result['publications'])} publications; dry run left all files unchanged.")
            report_outcome('dry-run', previous)
            return 0
        temporary = OUTPUT.with_suffix('.json.tmp')
        temporary.write_text(json.dumps(result, indent=4, ensure_ascii=False) + '\n', encoding='utf-8')
        temporary.replace(OUTPUT)
        report_outcome('updated', result)
        print(f"Updated {len(result['publications'])} publications, {result['totalCitations']} citations.")
        return 0
    except ScholarAccessBlocked as exc:
        report_outcome('blocked', previous, str(exc))
        if args.skip_blocked:
            print('::warning title=Scholar refresh blocked::Google denied this network. No citations or publications were updated; the saved profile is unchanged.')
            print(str(exc), file=sys.stderr)
            return 0
        print(f'ERROR: {exc}\nExisting data/research.json has been preserved.', file=sys.stderr)
        return 1
    except (requests.RequestException, ValueError, OSError) as exc:
        print(f'ERROR: {exc}\nExisting data/research.json has been preserved.', file=sys.stderr)
        report_outcome('failed', previous, str(exc))
        return 1


if __name__ == '__main__':
    sys.exit(main())
