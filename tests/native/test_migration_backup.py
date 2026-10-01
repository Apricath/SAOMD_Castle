"""Exercise backup byte preservation and fail-closed migration on real files."""
import ctypes
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from tools.build.config import cfg, ROOT

class Backup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        binary=cfg.host/'backup-host.dll'
        subprocess.run([str(cfg.gcc),'-shared','-O2','-Wall','-Wextra','-Werror',
                        '-I',str(ROOT/'src/native'),str(ROOT/'tests/native/test_migration_backup.c'),
                        '-o',str(binary)],check=True)
        cls.lib=ctypes.CDLL(str(binary))
        cls.lib.test_backup.argtypes=[ctypes.c_char_p,ctypes.c_void_p,ctypes.c_size_t]
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(dir=cfg.host)
        self.addCleanup(self.folder.cleanup)
        self.path=Path(self.folder.name)/'state.bin'
    def backup(self,data):
        return self.lib.test_backup(str(self.path).encode(),data,len(data))
    def test_legacy_copy_retry_and_distinct_snapshots(self):
        for version in (2,3):
            for tail in (b'first',b'second'):
                data=struct.pack('<II',0x4353544c,version)+tail
                self.path.write_bytes(data)
                self.assertEqual(self.backup(data),0)
                self.assertEqual(self.backup(data),0)
                self.assertEqual(self.path.read_bytes(),data)
        copies=list(self.path.parent.glob('*.bak'))
        self.assertEqual(len(copies),4)
        self.assertEqual({p.read_bytes()[8:] for p in copies},{b'first',b'second'})
    def test_existing_damaged_backup_blocks_without_overwriting(self):
        data=struct.pack('<II',0x4353544c,3)+b'original'
        self.assertEqual(self.backup(data),0)
        copy=next(self.path.parent.glob('*.bak'));copy.write_bytes(b'corrupt')
        self.assertEqual(self.backup(data),1)
        self.assertEqual(copy.read_bytes(),b'corrupt')
    def test_unwritable_destination_blocks(self):
        self.path=self.path/'missing'/'state.bin'
        self.assertEqual(self.backup(struct.pack('<II',0x4353544c,3)),1)
    def test_v4_needs_no_legacy_copy(self):
        self.assertEqual(self.backup(struct.pack('<II',0x4353544c,4)),0)
        self.assertEqual(list(self.path.parent.iterdir()),[])

if __name__=='__main__':unittest.main()
