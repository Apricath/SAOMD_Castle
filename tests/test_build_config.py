"""Configuration boundary tests without APKs, private keys, or compilers."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class BuildConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.p=Path(self.temp.name)/'local.json'
        self.values=json.loads((ROOT/'config/build.example.json').read_text(encoding='utf8'))
    def run_config(self,updates=None):
        self.values.update(updates or {})
        self.p.write_text(json.dumps(self.values),encoding='utf8')
        return subprocess.run([sys.executable,'-c','from tools.build.config import cfg; print(cfg.work); print(cfg.apk)'],cwd=ROOT,
                              env=dict(os.environ,SAOMD_CONFIG=str(self.p),PYTHONUTF8='1'),capture_output=True,text=True,encoding='utf8')
    def test_project_relative_paths(self):
        r=self.run_config();self.assertEqual(r.returncode,0,r.stderr);self.assertIn(str(ROOT/'build/current'),r.stdout)
    def test_unicode_spaces(self):
        r=self.run_config({'work':'build/含中文 空格','dist':'dist/含中文 空格'});self.assertEqual(r.returncode,0,r.stderr)
    def test_reject_output_over_source(self):
        for path in ['src','tools/out','castle_rebuild','.',str(ROOT.parent)]:
            with self.subTest(path=path):self.assertNotEqual(self.run_config({'work':path}).returncode,0)
    def test_reject_overlapping_outputs(self):
        self.assertNotEqual(self.run_config({'work':'build/same','dist':'build/same/out'}).returncode,0)
    def test_reject_missing_field(self):
        self.values.pop('ndk');r=self.run_config();self.assertNotEqual(r.returncode,0);self.assertIn('Missing config field: ndk',r.stderr)
    def test_no_credentials_in_example(self):
        self.assertNotIn('password',self.values)
        self.assertEqual(self.values['store_password_env'],'SAOMD_STORE_PASSWORD')

if __name__=='__main__':unittest.main()
