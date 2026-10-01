"""Comparison must distinguish content changes from packaging/signature changes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[1]


class CompareReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.before, self.after = self.root / 'before.apk', self.root / 'after.apk'

    def archive(self, path, entries, compression=ZIP_STORED):
        with ZipFile(path, 'w', compression=compression) as z:
            for name, data in entries.items():
                z.writestr(name, data)

    def compare(self, *args):
        report = self.root / 'report.json'
        result = subprocess.run([sys.executable, '-m', 'tools.build.compare_release',
                                 str(self.before), str(self.after), '--report', str(report), *args],
                                cwd=ROOT, capture_output=True)
        return result.returncode, json.loads(report.read_text(encoding='utf-8')) if report.exists() else None

    def test_same_payload_different_compression(self):
        entries = {'assets/test.txt': 'same content ' * 100}
        self.archive(self.before, entries)
        self.archive(self.after, entries, ZIP_DEFLATED)
        code, report = self.compare()
        self.assertEqual(code, 0)
        self.assertEqual(report['baseline_payload_tree_sha256'], report['candidate_payload_tree_sha256'])
        self.assertNotEqual(report['baseline_apk_sha256'], report['candidate_apk_sha256'])

    def test_changed_payload_fails(self):
        self.archive(self.before, {'classes.dex': 'before'})
        self.archive(self.after, {'classes.dex': 'after!'})
        code, report = self.compare()
        self.assertEqual(code, 1)
        self.assertEqual(report['payload_differences'][0]['path'], 'classes.dex')

    def test_missing_and_added_entries_fail(self):
        self.archive(self.before, {'old': 'same'})
        self.archive(self.after, {'new': 'same'})
        code, report = self.compare()
        self.assertEqual(code, 1)
        self.assertEqual(report['missing_entries'], ['old'])
        self.assertEqual(report['added_entries'], ['new'])

    def test_signature_policy_is_explicit(self):
        self.archive(self.before, {'classes.dex': 'same', 'META-INF/CERT.RSA': 'old'})
        self.archive(self.after, {'classes.dex': 'same', 'META-INF/CERT.RSA': 'new'})
        self.assertEqual(self.compare()[0], 0)
        self.assertEqual(self.compare('--include-signatures')[0], 1)

    def test_non_signature_meta_inf_is_not_ignored(self):
        self.archive(self.before, {'META-INF/NOTICE': 'old'})
        self.archive(self.after, {'META-INF/NOTICE': 'new'})
        self.assertEqual(self.compare()[0], 1)


if __name__ == '__main__':
    unittest.main()
