"""Signing loader tests use disposable values, never the project's credentials."""
import json,os,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tools.build.signing_env import dpapi,load_signing_environment

class SigningEnvironment(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.cfg=SimpleNamespace(filename=Path(self.temp.name)/'local.json',values={'store_password_env':'SAOMD_TEST_STORE','key_password_env':'SAOMD_TEST_KEY'})
  self.path=self.cfg.filename.with_name('signing.dpapi.json')
 def test_missing_file_does_not_change_environment(self):
  with patch.dict(os.environ,{},clear=True):self.assertEqual(load_signing_environment(self.cfg),[]);self.assertEqual(dict(os.environ),{})
 def test_existing_environment_takes_precedence(self):
  self.path.write_text('invalid-json')
  with patch.dict(os.environ,{'SAOMD_TEST_STORE':'supplied-store','SAOMD_TEST_KEY':'supplied-key'},clear=True):
   self.assertEqual(load_signing_environment(self.cfg),[])
   self.assertEqual(os.environ['SAOMD_TEST_STORE'],'supplied-store')
 def test_failure_does_not_partially_update_environment(self):
  self.path.write_text(json.dumps({'SAOMD_TEST_STORE':'aa'}))
  with patch.dict(os.environ,{},clear=True),patch('tools.build.signing_env.dpapi',return_value='dummy'.encode('utf-16-le')):
   with self.assertRaises(SystemExit):load_signing_environment(self.cfg)
   self.assertNotIn('SAOMD_TEST_STORE',os.environ)
 @unittest.skipUnless(os.name=='nt','Windows DPAPI requires Windows')
 def test_dpapi_roundtrip_and_partial_environment(self):
  values={'SAOMD_TEST_STORE':'disposable-store','SAOMD_TEST_KEY':'disposable-key'}
  ciphertext={k:dpapi(v.encode('utf-16-le'),True).hex() for k,v in values.items()}
  self.path.write_text(json.dumps(ciphertext))
  with patch.dict(os.environ,{'SAOMD_TEST_STORE':'existing'},clear=True):
   self.assertEqual(load_signing_environment(self.cfg),['SAOMD_TEST_KEY'])
   self.assertEqual(os.environ['SAOMD_TEST_STORE'],'existing')
   self.assertEqual(os.environ['SAOMD_TEST_KEY'],values['SAOMD_TEST_KEY'])

if __name__=='__main__':unittest.main()
