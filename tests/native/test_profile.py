import ctypes as c,json,subprocess,tempfile
from pathlib import Path
from tools.build.config import cfg, ROOT
HERE=cfg.host
dll=HERE/'profile-test.dll'
subprocess.run([str(cfg.gcc),'-shared','-Wall','-Wextra','-Werror',str(ROOT/'src/native/profile/profile.c'),'-o',str(dll)],check=True)
lib=c.CDLL(str(dll))
class Profile(c.Structure):_fields_=[('name',c.c_char*128),('comment',c.c_char*1024)]
for fn in ['profile_load','profile_store']:
 getattr(lib,fn).argtypes=[c.c_char_p,c.POINTER(Profile)];getattr(lib,fn).restype=c.c_int
lib.profile_valid.argtypes=[c.POINTER(Profile)];lib.profile_valid.restype=c.c_int
checks=[]
with tempfile.TemporaryDirectory() as temp:
 p=Path(temp)/'profile.bin';path=str(p).encode();out=Profile()
 assert lib.profile_load(path,c.byref(out))==0;checks.append('missing file')
 value=Profile('桐人'.encode(), '本地签名\n第二行'.encode())
 assert lib.profile_store(path,c.byref(value))==0
 assert lib.profile_load(path,c.byref(out))==1 and bytes(out)==bytes(value);checks.append('UTF8 round trip')
 value.comment=b'';assert lib.profile_store(path,c.byref(value))==0
 assert lib.profile_load(path,c.byref(out))==1 and out.comment==b'';checks.append('replace and empty comment')
 good=p.read_bytes()
 for invalid in [Profile(b'',b''),Profile(b'\xc0\xaf',b''),Profile(b'\xed\xa0\x80',b''),Profile(b'\xf4\x90\x80\x80',b''),Profile(b'a\nb',b'')]:
  assert lib.profile_store(path,c.byref(invalid))==-1 and p.read_bytes()==good
 checks.append('invalid input preserves old save')
 for bad in [good[:20],good+b'x',good[:15]+bytes([good[15]^1])+good[16:]]:
  p.write_bytes(bad);assert lib.profile_load(path,c.byref(out))==-1
 checks.append('corrupt truncated and extended save rejected')
 assert lib.profile_store(str(Path(temp)/'missing'/'bad.bin').encode(),c.byref(value))==-1;checks.append('write failure')
(HERE/'profile_validation.json').write_text(json.dumps({'status':'PASS','checks':checks},indent=2))
print('PASS',len(checks),'profile storage checks')
