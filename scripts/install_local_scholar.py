"""Set up an opt-in macOS daily Scholar check; no changes without --install."""
import argparse
from pathlib import Path
import plistlib
import subprocess
import sys
import os
import venv

ROOT = Path(__file__).resolve().parents[1]
LABEL = 'com.khannayyar.cv-scholar'


def launch_agent(python, worker, state, remote, branch, path):
    return {
        'Label': LABEL,
        'ProgramArguments': [str(python), str(worker), '--state-dir', str(state), '--remote', remote, '--branch', branch],
        'StartCalendarInterval': {'Hour': 8, 'Minute': 37},
        'RunAtLoad': False,
        'ProcessType': 'Background',
        'EnvironmentVariables': {'PATH': path, 'PYTHONUNBUFFERED': '1'},
        'StandardOutPath': str(state / 'refresh.log'),
        'StandardErrorPath': str(state / 'refresh-errors.log'),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--remote', default='https://github.com/khannayyar/cv.git')
    parser.add_argument('--branch', default='main')
    args = parser.parse_args(argv)
    state = Path.home() / 'Library' / 'Application Support' / 'CVScholar'
    plist = Path.home() / 'Library' / 'LaunchAgents' / (LABEL + '.plist')
    if not args.install:
        print('Preview only: --install creates a private virtual environment and a daily 08:37 Mac-local-time job.')
        print(f'Managed checkout and logs: {state}')
        print(f'Scheduler: {plist}')
        print('It can commit and push successful Scholar refreshes to your repository. No files or jobs were created.')
        return 0
    if sys.platform != 'darwin':
        parser.error('This scheduler is for macOS only.')
    state.mkdir(parents=True, exist_ok=True)
    environment = state / 'venv'
    venv.EnvBuilder(with_pip=True).create(environment)
    python = environment / 'bin' / 'python'
    subprocess.run([str(python), '-m', 'pip', 'install', '-r', str(ROOT / 'scripts' / 'requirements.txt')], check=True)
    # The worker stays in this checkout; reinstall if you move the repository.
    configuration = launch_agent(python, ROOT / 'scripts' / 'run_local_scholar.py', state,
                                 args.remote, args.branch, os.environ.get('PATH', '/usr/bin:/bin:/usr/sbin:/sbin'))
    plist.parent.mkdir(parents=True, exist_ok=True)
    plist.write_bytes(plistlib.dumps(configuration))
    domain = f'gui/{os.getuid()}'
    subprocess.run(['launchctl', 'bootout', f'{domain}/{LABEL}'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(['launchctl', 'bootstrap', domain, str(plist)], check=True)
    print('Installed daily eligibility check at 08:37 in your Mac\'s local timezone. It has not run yet.')
    print('Only refreshes when 15 days have elapsed since the saved successful update. Check the setup instructions before the first run.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
