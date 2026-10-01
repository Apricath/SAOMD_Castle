"""Build the explicitly configured phone or emulator APK; never operate a device."""
import hashlib,json,subprocess,sys,zipfile
import argparse
from pathlib import Path
from tools.build.config import cfg, ROOT
import os
import lief
from tools.build import zip_package as package_apk
from tools.build.elf_phdr import fix
from tools.build.release import VERSION, LABEL, EMULATOR
from tools.build.emulator_fixture import allow_local_emulator
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--prepare-only',action='store_true',help='Compile, package and align; keep unsigned intermediates under work, never claim an installable APK')
args=parser.parse_args()
if not args.prepare_only:
 from tools.build.signing_env import load_signing_environment
 load_signing_environment(cfg)
 if any(not os.environ.get(cfg.values[k]) for k in ('store_password_env','key_password_env')):
  raise SystemExit('Signing environment unavailable; restore local credentials or use --prepare-only')
HERE=cfg.resources
clang=cfg.clang
version=VERSION
label=LABEL
extra=['-DRESTORE_PROFILE',str(ROOT/'src/native/profile/profile.c'),str(ROOT/'src/native/castle/rules.c'),str(ROOT/'src/native/scout/scout.c'),str(ROOT/'src/native/rogue/rogue.c')]
if not EMULATOR:extra.append('-DCASTLE_BUILD_PHONE')
changes={p.relative_to(HERE/'patched_ui').as_posix():p.read_bytes() for p in (HERE/'patched_ui').rglob('*') if p.is_file()}

if True:
 with zipfile.ZipFile(package_apk.SOURCE) as z:manifest=z.read('AndroidManifest.xml')
 old='org.cocos2dx.cpp.AppActivity'.encode('utf-16le');new='org.cocos2dx.cpp.LogActivity'.encode('utf-16le')
 assert len(old)==len(new) and manifest.count(old)==1
 manifest=manifest.replace(old,new)
 old='android.support.multidex.MultiDexApplication'.encode('utf-16le');new='org.cocos2dx.cpp.CastleSlotsStartApplication'.encode('utf-16le')
 assert len(old)==len(new) and manifest.count(old)==1
 changes['AndroidManifest.xml']=manifest.replace(old,new)
 changes['classes2.dex']=(cfg.java_output/'dex/classes.dex').read_bytes()
if True:
 from tools.build.patch_analytics import patch
 with zipfile.ZipFile(package_apk.SOURCE) as z:changes['classes.dex'],analytics_report=patch(z.read('classes.dex'))
 (cfg.reports/'analytics_patch.json').write_text(json.dumps(analytics_report,indent=2))
for abi,target in [('armeabi-v7a','armv7a-linux-androideabi21'),('arm64-v8a','aarch64-linux-android21')]:
 out=cfg.work/'native'/abi;out.mkdir(parents=True,exist_ok=True)
 trace=out/'libcastletrace.so'
 subprocess.run([str(clang),'--target='+target,'-DCASTLE_EXPERIMENT','-shared','-fPIC','-O2','-Wall','-Wextra','-Werror','-I',str(cfg.generated),'-I',str(ROOT/'src/native'),str(ROOT/'src/native/bridge/trace.c'),str(ROOT/'src/native/castle/state.c'),*extra,'-llog','-ldl','-o',str(trace)],check=True)
 assert b'TEST FIXTURE' not in trace.read_bytes()
 with zipfile.ZipFile(package_apk.SOURCE) as z:raw=z.read('lib/'+abi+'/libcocos2dcpp.so')
 if EMULATOR and abi=='armeabi-v7a':raw=allow_local_emulator(raw)
 before=lief.ELF.parse(list(raw));elf=lief.ELF.parse(list(raw))
 if abi=='arm64-v8a':assert elf.relocate_phdr_table(lief.ELF.Binary.PHDR_RELOC.FILE_END)
 elf.add_library('libcastletrace.so');dest=out/'libcocos2dcpp.so';dest.write_bytes(elf.write_to_bytes())
 if abi=='arm64-v8a':fix(dest)
 after=lief.ELF.parse(list(dest.read_bytes()))
 for name in ['.text','.data.rel.ro','.rodata']:
  a,b=before.get_section(name),after.get_section(name)
  assert a.virtual_address==b.virtual_address,name
  assert bytes(a.content)==bytes(b.content),name
 changes['lib/'+abi+'/libcocos2dcpp.so']=dest.read_bytes()
 changes['lib/'+abi+'/libcastletrace.so']=trace.read_bytes()
package_apk.OUTPUT=HERE/'patched_assets'
package_apk.package(version,label,changes)
out=cfg.dist
unsigned=out/f'saomd-castle-rebuild-{version}-unsigned.apk'
aligned=out/f'saomd-castle-rebuild-{version}-aligned.apk'
signed=out/f'saomd-castle-rebuild-{version}.apk'
sdk=cfg.build_tools
subprocess.run([str(sdk/'zipalign.exe'),'-f','-p','4',str(unsigned),str(aligned)],check=True)
if args.prepare_only:
 pending=cfg.work/'pending-signature';pending.mkdir(exist_ok=True)
 for p in (unsigned,aligned):
  target=pending/p.name
  if target.exists():raise SystemExit('Prepared intermediate already exists; refusing to overwrite')
  p.replace(target)
 report={'status':'PREPARED, NOT SIGNED, NOT INSTALLABLE','emulator_only':EMULATOR,
         'aligned':str(pending/aligned.name),'runtime':'NOT RUN'}
 (cfg.reports/'package-preparation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
 print(json.dumps(report));raise SystemExit(0)
signer=[str(cfg.java),'-jar',str(sdk/'lib/apksigner.jar')]
subprocess.run(signer+['sign','--ks',str(cfg.keystore),'--ks-key-alias',cfg.values['key_alias'],'--ks-pass','env:'+cfg.values['store_password_env'],'--key-pass','env:'+cfg.values['key_password_env'],'--out',str(signed),str(aligned)],check=True)
subprocess.run(signer+['verify','--verbose',str(signed)],check=True)
with zipfile.ZipFile(signed) as z:
 assert z.testzip() is None
 for path in (HERE/'patched_assets').rglob('*.bin'):assert z.read('assets/en/data/'+path.relative_to(HERE/'patched_assets').as_posix())==path.read_bytes()
 for name,raw in changes.items():
  if name=='AndroidManifest.xml':assert z.read(name)==raw.replace(package_apk.OLD_PACKAGE.decode().encode('utf-16le'),package_apk.NEW_PACKAGE.decode().encode('utf-16le'))
  elif name!='classes.dex':assert z.read(name)==raw
  else:
   import struct,zlib
   final=z.read(name);assert package_apk.OLD_PACKAGE not in final and final.count(package_apk.NEW_PACKAGE)==1
   assert final[12:32]==hashlib.sha1(final[32:]).digest() and struct.unpack_from('<I',final,8)[0]==zlib.adler32(final[12:])&0xffffffff
   for row in analytics_report:assert final[row['code_offset']+16:row['code_offset']+22]==bytes.fromhex(row['after'])
h=hashlib.sha256()
with signed.open('rb') as f:
 for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
report={'apk':str(signed),'sha256':h.hexdigest(),'bytes':signed.stat().st_size,'zip_crc':'PASS','signature':'PASS','abis':['armeabi-v7a','arm64-v8a'],'emulator_fixtures':EMULATOR,'runtime_arm64':'NOT RUN','runtime_emulator':'NOT RUN','phone_release':not EMULATOR,'status':'emulator preview; gameplay acceptance pending' if EMULATOR else 'full phone package; phone acceptance pending'}
(cfg.reports/'package-validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
(out/f'{version}-validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
# Only validated, reproducible intermediate files are removed. Signed releases stay.
for intermediate in (unsigned,aligned):
 assert intermediate.resolve().parent==out.resolve() and intermediate!=signed
 intermediate.unlink()
print(json.dumps(report,indent=2))
