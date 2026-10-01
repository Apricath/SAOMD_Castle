"""Validate new ABI hooks against the pristine APK and packaged patch libraries."""
import argparse,hashlib,io,json,struct,sys
from pathlib import Path
from zipfile import ZipFile
from tools.build.config import cfg, ROOT
from tools.build.release import APK_NAME, EMULATOR
from tools.build.emulator_fixture import allow_local_emulator
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--prepared',action='store_true',help='Audit the aligned unsigned intermediate, without claiming signature validation')
args=parser.parse_args()
apk_path=(cfg.work/'pending-signature'/APK_NAME.replace('.apk','-aligned.apk')) if args.prepared else cfg.dist/APK_NAME
from elftools.elf.elffile import ELFFile
from capstone import Cs,CS_ARCH_ARM,CS_ARCH_ARM64,CS_MODE_ARM,CS_MODE_THUMB
rows=json.loads((cfg.generated/'scoring.json').read_text(encoding='utf8'))['quests']
table=b''.join(struct.pack('<10I',r['quest'],*r['cutoffs'],*[m[1] for m in r['missions']],*[m[2] for m in r['missions']]) for r in rows)
report=[]
with ZipFile(cfg.apk) as original,ZipFile(apk_path) as apk:
 for abi,ptr,entry,prologue,vtable,invoke in [
  ('armeabi-v7a',4,0x75e6a0,'2de9f04b82b09046',0x142bbec,0x79efe9),
  ('arm64-v8a',8,0xdd3ae8,'f85fbca9f65701a9f44f02a9fd7b03a9',0x21e8290,0xe3c70c)]:
  native=original.read('lib/'+abi+'/libcocos2dcpp.so');elf=ELFFile(io.BytesIO(native))
  def read(addr,n):
   for seg in elf.iter_segments():
    if seg['p_type']=='PT_LOAD' and seg['p_vaddr']<=addr and addr+n<=seg['p_vaddr']+seg['p_filesz']:
     offset=seg['p_offset']+addr-seg['p_vaddr'];return native[offset:offset+n]
   raise AssertionError(hex(addr))
  expected=bytes.fromhex(prologue);assert read(entry,len(expected))==expected
  md=Cs(CS_ARCH_ARM if ptr==4 else CS_ARCH_ARM64,CS_MODE_THUMB if ptr==4 else CS_MODE_ARM)
  instructions=list(md.disasm(expected,entry));assert sum(i.size for i in instructions)==len(expected)
  assert all(i.mnemonic in ('push.w','sub','mov','stp') and 'pc' not in i.op_str for i in instructions)
  if ptr==8:
   relocations={r['r_offset']:r['r_addend'] for r in elf.get_section_by_name('.rela.dyn').iter_relocations() if r['r_info_type']==1027}
   actual=relocations[vtable+6*ptr]
  else:actual=struct.unpack('<I',read(vtable+6*ptr,ptr))[0]
  assert actual==invoke
  menu_vt,show,hide=(0x147d508,0x6dcb95,0x6dcd45) if ptr==4 else (0x2288f40,0xcfcc48,0xcfcf30)
  def slot(vt,index):return struct.unpack('<I',read(vt+index*ptr,ptr))[0] if ptr==4 else relocations[vt+index*ptr]
  assert (slot(menu_vt,198),slot(menu_vt,199))==(show,hide)
  # Confirm the native busy flag used to block taps during show/hide.
  show_ins=list(md.disasm(read(show&~1,120),show&~1))
  busy_offset='#0x262]' if ptr==4 else '#0x32a]'
  assert any(i.mnemonic.startswith('strb') and busy_offset in i.op_str for i in show_ins)
  patch=apk.read('lib/'+abi+'/libcastletrace.so')
  assert table in patch and b'R24 Castle launch ABI=%u state=4 slay=1' in patch
  roster_vt,refresh,filter_addr,filter_code=(0x14f39ac,0x9e2005,0x883364,'2de9f04fa5b08146') if ptr==4 else (0x237a900,0x11a8758,0xfa0a40,'fc6fbaa9fa6701a9f85f02a9f65703a9')
  assert slot(roster_vt,230)==refresh
  edit_vt,edit_refresh=(0x14f3e18,0x9e4399) if ptr==4 else (0x237b220,0x11abbe0)
  assert slot(edit_vt,232)==edit_refresh
  assert read(filter_addr,len(bytes.fromhex(filter_code)))==bytes.fromhex(filter_code)
  assert b'SLAY roster owned Filter' in patch
  assert b'SCOUT installed native offline OS pool' in patch
  assert b'TEST FIXTURE' not in patch
  report.append({'abi':abi,'pristine_native_sha256':hashlib.sha256(native).hexdigest(),'getter':hex(entry),'prologue':prologue,'relocated_instructions':[i.mnemonic+' '+i.op_str for i in instructions],'result_callback_slot':hex(vtable+6*ptr),'expected_invoke':hex(invoke),'packaged_scoring_rows':len(rows),'menu_show':hex(show),'menu_hide':hex(hide),'menu_busy_flag':busy_offset,'status':'PASS'})
result={'checks':report,'emulator':'ARM32 fixture only; NOT STARTED' if EMULATOR else 'NO emulator fixture','runtime_validation':'NOT RUN'}
rows=[]
with ZipFile(cfg.apk) as original,ZipFile(apk_path) as apk:
 for abi,hooks in [
  ('armeabi-v7a',[(0x6d18e4,'2de9f04fc3b0dff8b0450746'),(0x6d11bc,'2de9304804460d46'),(0xb15b10,'2de9f04fb7b08246'),(0x750b50,'2de9f04788b0dff8b0a00446'),(0x6d29c4,'2de9f04b8eb00446'),(0xb09720,'2de9f041a0b00446')]),
  ('arm64-v8a',[(0xcecfcc,'fc6fbaa9fa6701a9f85f02a9f65703a9'),(0xcec5e0,'f44fbea9fd7b01a9fd430091f30300aa'),(0x13872e0,'fc6fbaa9fa6701a9f85f02a9f65703a9'),(0xdbcb50,'f85fbca9f65701a9f44f02a9fd7b03a9'),(0xceeba8,'f85fbca9f65701a9f44f02a9fd7b03a9'),(0x1374da4,'fc6fbba9f85f01a9f65702a9f44f03a9')])]:
  native=original.read('lib/'+abi+'/libcocos2dcpp.so')
  if EMULATOR and abi=='armeabi-v7a':native=allow_local_emulator(native)
  elf=ELFFile(io.BytesIO(native))
  packaged=ELFFile(io.BytesIO(apk.read('lib/'+abi+'/libcocos2dcpp.so')))
  for section in ['.text','.data.rel.ro','.rodata']:
   a,b=elf.get_section_by_name(section),packaged.get_section_by_name(section)
   assert a['sh_addr']==b['sh_addr'] and a.data()==b.data()
  def read(addr,n):
   for s in elf.iter_segments():
    if s['p_type']=='PT_LOAD' and s['p_vaddr']<=addr and addr+n<=s['p_vaddr']+s['p_filesz']:
     p=s['p_offset']+addr-s['p_vaddr'];return native[p:p+n]
   raise AssertionError(hex(addr))
  md=Cs(CS_ARCH_ARM if abi=='armeabi-v7a' else CS_ARCH_ARM64,CS_MODE_THUMB if abi=='armeabi-v7a' else CS_MODE_ARM)
  # Native BattlePlayer computes actual HP minus animated HP into the delta.
  # Pin both layouts before accepting direct one-time initial HUD alignment.
  hud_address,hud_bytes=(0x815346,'41f228402044b8eec00a90ed001a41f22c40204430ee410a80ed000a') if abi=='armeabi-v7a' else (0xef5b40,'60b25dbd68c64c390100221e2038201e60b61dbd')
  assert read(hud_address,len(bytes.fromhex(hud_bytes)))==bytes.fromhex(hud_bytes)
  for addr,h in hooks:
   b=bytes.fromhex(h);assert read(addr,len(b))==b
   instructions=list(md.disasm(b,addr));assert sum(i.size for i in instructions)==len(b)
   rows.append({'abi':abi,'address':hex(addr),'instructions':[i.mnemonic+' '+i.op_str for i in instructions]})
  battle_hooks=[(0x81cabc,'2de9f04f81b02ded108b'),(0x82b940,'2de9f04184b00446'),(0x5bb318,'2de9f04b84b00446')] if abi=='armeabi-v7a' else [(0xf01f74,'ef3bb66ded33016deb2b026de923036d'),(0xf19d08,'fa67bba9f85f01a9f65702a9f44f03a9'),(0xb38278,'fc6fbaa9fa6701a9f85f02a9f65703a9')]
  for addr,h in battle_hooks:
   expected=bytes.fromhex(h);assert read(addr,len(expected))==expected
   instructions=list(md.disasm(expected,addr));assert sum(i.size for i in instructions)==len(expected)
   assert all('pc' not in i.op_str and i.mnemonic not in ('bl','b','blx','adr','adrp') for i in instructions)
   copied=(len(expected)+3)&~3 if abi=='armeabi-v7a' else len(expected)
   assert copied%4==0
   rows.append({'abi':abi,'address':hex(addr),'purpose':'R22 enemy stats / HP recovery',
                'instructions':[i.mnemonic+' '+i.op_str for i in instructions],
                'trampoline_jump_offset':copied,'continuation':hex(addr+len(expected))})
  if abi=='armeabi-v7a':
   assert struct.unpack('<I',read(0x6d1e9c,4))[0]==0xea28d0
   relocated=bytearray(bytes.fromhex(hooks[0][1]));relocated[6:10]=bytes.fromhex('dff81840')
   ins=list(md.disasm(relocated,0x1000))[2]
   assert ins.mnemonic=='ldr.w' and ins.op_str=='r4, [pc, #0x18]'
   assert ((ins.address+4)&~3)+0x18==0x1020
   assert struct.unpack('<I',read(0x750c08,4))[0]==0xe23662
   relocated=bytearray(bytes.fromhex(hooks[3][1]));relocated[6:10]=bytes.fromhex('dff818a0')
   ins=list(md.disasm(relocated,0x1000))[2]
   assert ins.mnemonic=='ldr.w' and ins.op_str=='sl, [pc, #0x18]'
   assert ((ins.address+4)&~3)+0x18==0x1020
  patch=apk.read('lib/'+abi+'/libcastletrace.so')
  # R20 restart-based reset makes the old in-place full-refresh branch dead.
  for marker in [b'SLAY reward display quest=',b'CASTLE ENTRY resume',b'CASTLE skip unsupported Floor Reward',b'CASTLE MENU action=',b'CASTLE MENU apply action=',b'castle-menu-action.txt',b'TEST PRESET event=',b'TEST SLOT active']:
   assert marker in patch,(abi,marker)
  for marker in [b'RULE ENEMY request=',b'RULE ENTRY request=',b'RULE ENEMY ATK request=',b'Legacy state backup failed',b'Difficulty / Draft',b'Difficulty / Locked',b'Character has a banned Ability Filter tag.']:
   assert marker in patch,(abi,marker)
 for p in (cfg.resources/'patched_assets').rglob('*.bin'):
  assert apk.read('assets/en/data/'+p.relative_to(cfg.resources/'patched_assets').as_posix())==p.read_bytes()
 manifest=apk.read('AndroidManifest.xml')
 assert 'org.cocos2dx.cpp.CastleSlotsStartApplication'.encode('utf-16le') in manifest
 dex=apk.read('classes2.dex')
 for name in [b'CastleSlotsStartApplication;',b'CastleSlots;',b'LogActivity;']:assert name in dex
 assert b'castle-menu-action.txt' in dex
 assert b'Landroid/support/multidex/MultiDexApplication;' in dex
 ui=cfg.resources/'patched_ui/assets/en/ui/quest/quest_event_top_s.csb'
 assert apk.read('assets/en/ui/quest/quest_event_top_s.csb')==ui.read_bytes()
 import zlib
 from tools.build.data.flatbuffer_tools import Data
 d=Data(zlib.decompress(ui.read_bytes()[16:]))
 def txt(t,f):
  p=d.target(t,f);return d.raw[p+4:p+4+d.u32(p)].decode() if p else ''
 def widget(n):
  p=d.target(n,2)
  for _ in range(8):
   try:
    name=txt(p,0)
    if name and len(name)<100 and all(c.isprintable() for c in name):return p
   except (UnicodeError,ValueError,struct.error):pass
   p=d.target(p,0)
  raise AssertionError('Missing widget')
 def walk(n):
  w=widget(n);found=[]
  if txt(w,0)=='button_dungeon_detail':found.append(d.number(w,6))
  if txt(w,0)=='button_gold_rewards':assert d.number(w,6)!=0x43535438
  for c in d.vector(n,1):found+=walk(c)
  return found
 assert walk(d.target(d.root,3))==[0x43535438]
report=result
report.update(artifact=str(apk_path),artifact_state='unsigned intermediate; NOT INSTALLABLE' if args.prepared else 'signed package; see separate signature report')
report.update(ui_hooks=rows,thumb_literal_relocation='PASS: PC + 0x18 resolves to trampoline+32; original relative literal preserved',final_apk_resource_overlay='PASS',settings_and_slot_bootstrap='PASS; runtime pending')
(cfg.reports/('abi_preparation.json' if args.prepared else 'abi_validation.json')).write_text(json.dumps(report,indent=2),encoding='utf8')
print('PASS: twelve UI hooks, two Thumb literal relocations, packaged markers, native code/data preserved, resource overlay')

# Slay-only header cleanup uses the original event-list refresh slot.
for abi,table,pointer,expected in [('armeabi-v7a',0x147b6cc,4,0x750581),('arm64-v8a',0x22850e0,8,0xdbc21c)]:
 with ZipFile(cfg.apk) as archive: raw=archive.read('lib/'+abi+'/libcocos2dcpp.so')
 elf=ELFFile(io.BytesIO(raw));slot=table+203*pointer
 segment=next(seg for seg in elf.iter_segments() if seg['p_type']=='PT_LOAD' and seg['p_vaddr']<=slot<seg['p_vaddr']+seg['p_filesz'])
 offset=slot-segment['p_vaddr']+segment['p_offset']
 value=int.from_bytes(raw[offset:offset+pointer],'little')
 if pointer==8:
  value=next(r['r_addend'] for r in elf.get_section_by_name('.rela.dyn').iter_relocations() if r['r_offset']==slot)
 assert value==expected,('Slay entrance refresh ABI',abi)
print('PASS: Slay header refresh slot on both ABIs')

for abi,table,ptr,init,confirm,bind in [('armeabi-v7a',0x153edac,4,0xb9e635,0xba3109,0xd0e094),('arm64-v8a',0x2414e90,8,0x144d80c,0x145457c,0x16b047c)]:
 with ZipFile(cfg.apk) as archive:raw=archive.read('lib/'+abi+'/libcocos2dcpp.so')
 elf=ELFFile(io.BytesIO(raw))
 rel={r['r_offset']:r['r_addend'] for r in elf.get_section_by_name('.rela.dyn').iter_relocations()} if ptr==8 else {}
 def data(a,n):
  s=next(s for s in elf.iter_segments() if s['p_type']=='PT_LOAD' and s['p_vaddr']<=a<a+n<=s['p_vaddr']+s['p_filesz'])
  at=a-s['p_vaddr']+s['p_offset'];return raw[at:at+n]
 for index,expected in [(226,confirm),(227,init)]:
  at=table+ptr*index;assert (rel[at] if ptr==8 else int.from_bytes(data(at,4),'little'))==expected
 assert data(bind,4)==(bytes.fromhex('00f54470') if ptr==4 else bytes.fromhex('f657bda9'))
 patch=(cfg.work/'native'/abi/'libcastletrace.so').read_bytes()
 for marker in (b'slay-castle-v3.bin',b'slay_available_button',b'SLAY Filter available toggle'):assert marker in patch
 with ZipFile(apk_path) as archive:
  name='assets/en/ui/common/common_popup_sort_s.csb';assert archive.read(name)==(cfg.resources/'patched_ui'/name).read_bytes()
print('PASS: Slay native Sort/Filter init, confirm, callback binding and private resource overlay')
