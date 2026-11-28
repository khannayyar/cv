"""Refresh Scholar in an isolated local checkout and publish only validated data."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

DEFAULT_REMOTE = 'https://github.com/khannayyar/cv.git'
DEFAULT_STATE = Path.home() / 'Library' / 'Application Support' / 'CVScholar'


def command(arguments, cwd=None):
    env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GIT_SSH_COMMAND': 'ssh -o BatchMode=yes -o ConnectTimeout=15',
           'GIT_COMMITTER_NAME': 'CV Scholar Automation',
           'GIT_COMMITTER_EMAIL': 'khannayyar@users.noreply.github.com'}
    subprocess.run(arguments, cwd=cwd, env=env, check=True, timeout=600)


def git_output(checkout, *arguments):
    return subprocess.check_output(['git', '-C', str(checkout), *arguments], text=True).strip()


def publish(checkout, branch):
    command(['git', 'push', 'origin', f'HEAD:{branch}'], cwd=checkout)


def refresh(state, remote, branch):
    checkout = state / 'checkout'
    if not (checkout / '.git').exists():
        command(['git', 'clone', '--single-branch', '--branch', branch, remote, str(checkout)])
    if git_output(checkout, 'remote', 'get-url', 'origin') != remote:
        raise RuntimeError('Managed checkout has a different remote. Review it before continuing.')
    # This checkout is owned by the automation; never use the IDE working directory.
    if git_output(checkout, 'status', '--porcelain'):
        raise RuntimeError(f'Uncommitted changes in {checkout}. They were preserved; review them before the next run.')
    command(['git', 'fetch', 'origin', branch], cwd=checkout)
    try:
        command(['git', 'rebase', f'origin/{branch}'], cwd=checkout)
    except subprocess.CalledProcessError:
        command(['git', 'rebase', '--abort'], cwd=checkout)
        raise RuntimeError('Remote changes conflict with a pending update. The local commit is preserved; resolve it manually.')
    # A previous push can fail after a successful fetch. Publish that retained commit
    # before making any new Scholar requests.
    if git_output(checkout, 'rev-parse', 'HEAD') != git_output(checkout, 'rev-parse', f'origin/{branch}'):
        publish(checkout, branch)
    command([sys.executable, 'scripts/update_research.py', '--if-due'], cwd=checkout)
    changed = git_output(checkout, 'diff', '--name-only')
    if not changed:
        print('No update needed. No commit or deployment requested.', flush=True)
        return
    if changed.splitlines() != ['data/research.json']:
        raise RuntimeError('Unexpected modified files; nothing was committed. Review the managed checkout.')
    command(['git', 'add', '--', 'data/research.json'], cwd=checkout)
    command(['git', '-c', 'user.name=CV Scholar Automation',
             '-c', 'user.email=khannayyar@users.noreply.github.com',
             'commit', '-m', 'Update Scholar publications and citation metrics'], cwd=checkout)
    publish(checkout, branch)
    print('Validated Scholar update pushed. GitHub Pages will rebuild from the push.', flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state-dir', type=Path, default=DEFAULT_STATE)
    parser.add_argument('--remote', default=DEFAULT_REMOTE)
    parser.add_argument('--branch', default='main')
    args = parser.parse_args(argv)
    args.state_dir.mkdir(parents=True, exist_ok=True)
    with (args.state_dir / 'refresh.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Another local Scholar refresh is running; skipped.')
            return 0
        print(f'Local Scholar check: {datetime.now(timezone.utc).isoformat()}', flush=True)
        try:
            refresh(args.state_dir, args.remote, args.branch)
            return 0
        except (subprocess.SubprocessError, RuntimeError, OSError) as exc:
            print(f'Local refresh stopped: {exc}. No automatic retry in this run.', file=sys.stderr)
            return 1


if __name__ == '__main__':
    sys.exit(main())
