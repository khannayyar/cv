"""Local Git integration tests; no Google requests, GitHub pushes or scheduler installs."""
import contextlib
import importlib.util
import io
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/f'{name}.py')
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result
worker=module('run_local_scholar')
installer=module('install_local_scholar')

class LocalScholarTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.remote=self.root/'origin.git';self.seed=self.root/'seed';self.state=self.root/'state'
        def git(*args):subprocess.run(['git',*map(str,args)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        git('init','--bare',self.remote);git('init','-b','main',self.seed)
        (self.seed/'data').mkdir();(self.seed/'data/research.json').write_text('{"lastUpdated":"2026-01-01"}\n')
        git('-C',self.seed,'add','.');git('-C',self.seed,'-c','user.name=Test','-c','user.email=test@example.com','commit','-m','Initial')
        git('-C',self.seed,'remote','add','origin',self.remote);git('-C',self.seed,'push','origin','main')
        self.real_command=worker.command
    def tearDown(self):self.temp.cleanup()
    def fake_fetch(self,args,cwd=None):
        if args[0]==sys.executable:
            (Path(cwd)/'data/research.json').write_text('{"lastUpdated":"2026-11-28"}\n')
        else:self.real_command(args,cwd)
    def run_worker(self):return worker.main(['--state-dir',str(self.state),'--remote',str(self.remote)])
    def test_refresh_publishes_only_managed_data(self):
        self.state.mkdir()
        with patch.object(worker,'command',side_effect=self.fake_fetch):worker.refresh(self.state,str(self.remote),'main')
        published=subprocess.check_output(['git','--git-dir',str(self.remote),'show','main:data/research.json'],text=True)
        self.assertIn('2026-11-28',published)
        self.assertIn('2026-01-01',(self.seed/'data/research.json').read_text())
        identity=worker.git_output(self.state/'checkout','log','-1','--format=%an <%ae>')
        self.assertEqual(identity,'CV Scholar Automation <khannayyar@users.noreply.github.com>')
    def test_failed_push_is_preserved_and_retried_before_refresh(self):
        self.state.mkdir()
        with patch.object(worker,'command',side_effect=self.fake_fetch),patch.object(worker,'publish',side_effect=subprocess.CalledProcessError(1,['git','push'])):
            with self.assertRaises(subprocess.CalledProcessError):worker.refresh(self.state,str(self.remote),'main')
        events=[];actual_publish=worker.publish
        def publish(checkout,branch):events.append('publish');actual_publish(checkout,branch)
        def no_change(args,cwd=None):
            if args[0]==sys.executable:events.append('eligibility')
            else:self.real_command(args,cwd)
        with patch.object(worker,'command',side_effect=no_change),patch.object(worker,'publish',side_effect=publish):worker.refresh(self.state,str(self.remote),'main')
        self.assertEqual(events,['publish','eligibility'])
    def test_fetch_failure_preserves_previous_data(self):
        def fail(args,cwd=None):
            if args[0]==sys.executable:raise subprocess.CalledProcessError(1,args)
            self.real_command(args,cwd)
        with patch.object(worker,'command',side_effect=fail):self.assertEqual(self.run_worker(),1)
        self.assertIn('2026-01-01',(self.state/'checkout/data/research.json').read_text())
    def test_unexpected_local_edits_are_preserved(self):
        self.state.mkdir()
        with patch.object(worker,'command',side_effect=self.fake_fetch):worker.refresh(self.state,str(self.remote),'main')
        note=self.state/'checkout/personal-note.txt';note.write_text('Preserve this edit')
        with patch.object(worker,'command') as command:
            self.assertEqual(self.run_worker(),1)
            command.assert_not_called()
        self.assertEqual(note.read_text(),'Preserve this edit')

    def test_rebase_conflict_preserves_pending_commit(self):
        self.state.mkdir()
        with patch.object(worker,'command',side_effect=self.fake_fetch),patch.object(worker,'publish',side_effect=subprocess.CalledProcessError(1,['git','push'])):
            with self.assertRaises(subprocess.CalledProcessError):worker.refresh(self.state,str(self.remote),'main')
        checkout=self.state/'checkout';pending=worker.git_output(checkout,'rev-parse','HEAD')
        (self.seed/'data/research.json').write_text('{"lastUpdated":"2026-11-27","curated":"new metadata"}\n')
        self.real_command(['git','add','.'],cwd=self.seed)
        self.real_command(['git','-c','user.name=Test','-c','user.email=test@example.com','commit','-m','Concurrent remote edit'],cwd=self.seed)
        self.real_command(['git','push','origin','main'],cwd=self.seed)
        self.assertEqual(self.run_worker(),1)
        self.assertEqual(worker.git_output(checkout,'rev-parse','HEAD'),pending)
        self.assertFalse(worker.git_output(checkout,'status','--porcelain'))
        self.assertIn('2026-11-28',(checkout/'data/research.json').read_text())

    def test_installer_preview_has_no_side_effects(self):
        home=self.root/'new-home'
        with patch.object(installer.Path,'home',return_value=home),contextlib.redirect_stdout(io.StringIO()):self.assertEqual(installer.main([]),0)
        self.assertFalse(home.exists())
    def test_calendar_configuration_preserves_paths_with_spaces(self):
        state=self.root/'Application Support'
        config=installer.launch_agent(state/'venv/bin/python',ROOT/'scripts/run_local_scholar.py',state,str(self.remote),'main','/usr/bin:/bin')
        config=plistlib.loads(plistlib.dumps(config))
        self.assertEqual(config['StartCalendarInterval'],{'Hour':8,'Minute':37})
        self.assertIn(str(state),config['ProgramArguments'])
        self.assertFalse(config['RunAtLoad'])

if __name__=='__main__':unittest.main()
