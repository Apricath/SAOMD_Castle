"""Static Scout ABI/resource checks. Never starts Android or an emulator."""
import hashlib,io,json,struct
from pathlib import Path
from zipfile import ZipFile
from tools.build.config import cfg,ROOT
from elftools.elf.elffile import ELFFile
from capstone import Cs,CS_ARCH_ARM,CS_ARCH_ARM64,CS_MODE_THUMB,CS_MODE_ARM
from tools.build.scout_catalog import roster,OS_IDS,RATES
from tools.build.data.flatbuffer_tools import Data
from tools.analysis.scout_assets import unpack
from tools.build.scout_visuals import still_paths,still_size,COVER_SIZE
from PIL import Image

def main():
    report={'runtime':'NOT RUN','abis':[]}
    with ZipFile(cfg.apk) as z:
        cards=roster(z)
        for abi,ptr,table,parsers,callbacks,helpers in [
            ('armeabi-v7a',4,0x1438bcc,[0xae2be1,0xae270d,0xae0ed1],
             [(0x143b754,0xae2be1),(0x143b6fc,0xae270d),(0x143b64c,0xae0ed1)],
             [(0x5d26cc,'2de9'),(0xdfa834,'10b5')]),
            ('arm64-v8a',8,0x2202188,[0x1337ae4,0x133735c,0x1334ef8],
             [(0x2207898,0x1337ae4),(0x22077e8,0x133735c),(0x2207688,0x1334ef8)],
             [(0xb5dbfc,'f44f'),(0x180fa20,'f44f')])]:
            raw=z.read('lib/'+abi+'/libcocos2dcpp.so');elf=ELFFile(io.BytesIO(raw))
            def read(a,n):
                for s in elf.iter_segments():
                    if s['p_type']=='PT_LOAD' and s['p_vaddr']<=a and a+n<=s['p_vaddr']+s['p_filesz']:
                        p=s['p_offset']+a-s['p_vaddr'];return raw[p:p+n]
                raise AssertionError(hex(a))
            rel={r['r_offset']:r['r_addend'] for r in elf.get_section_by_name('.rela.dyn').iter_relocations() if r['r_info_type']==1027} if ptr==8 else {}
            def slot(t,n):
                a=t+n*ptr
                return struct.unpack('<I',read(a,4))[0] if ptr==4 else rel[a]
            expected=[0xaa2f25,0xaa2f29,0xaa2f2d] if ptr==4 else [0x12c6d14,0x12c6d18,0x12c6d1c]
            assert [slot(table,n) for n in (83,84,85)]==expected
            # RTTI-derived std::function operator() addresses, not guessed ABI
            # offsets. Model allocation/copy/destruction stays in these parsers.
            for vt,fn in callbacks:assert slot(vt,6)==fn,(abi,hex(vt),hex(slot(vt,6)))
            markers=[dict(address=hex(p),head=read(p&~1,12).hex()) for p in parsers]
            patch=(cfg.work/'native'/abi/'libcastletrace.so').read_bytes()
            assert b'offline-scout-v1.bin' in patch and b'SCOUT committed request=' in patch
            assert b'SCOUT FIX1 footer unlocked' in patch
            assert b'SCOUT FIX2 character scene transition accepted=' in patch
            assert b'SCOUT FIX3 still group=' in patch
            still,head=(0x9b5e1c,'2de9f04f9bb00746') if ptr==4 else (0x1165d1c,'fc6fbaa9fa6701a9f85f02a9f65703a9')
            assert read(still,len(bytes.fromhex(head))).hex()==head
            report.setdefault('still_entry',{})[abi]=dict(address=hex(still),prologue=head)
            scene,head=(0x5ac0ac,'2de930480d460446') if ptr==4 else (0xb2377c,'f44fbea9fd7b01a9fd430091f40301aa')
            assert read(scene,len(bytes.fromhex(head))).hex()==head
            report.setdefault('scene_entry',{})[abi]=dict(address=hex(scene),prologue=head,character_type=2,scene=10,subscene=102)
            sites=[(0x9c00d0,'0121','0021'),(0x9c0138,'0021','0121')] if ptr==4 else [(0x1173c4c,'e1030032','e1031f2a'),(0x1173cc4,'e1031f2a','21008052')]
            md=Cs(CS_ARCH_ARM if ptr==4 else CS_ARCH_ARM64,CS_MODE_THUMB if ptr==4 else CS_MODE_ARM)
            entry=[]
            for address,before,after in sites:
                assert read(address,len(bytes.fromhex(before))).hex()==before
                ins=list(md.disasm(bytes.fromhex(after),address));assert len(ins)==1 and ins[0].mnemonic in ('mov','movs')
                entry.append(dict(address=hex(address),before=before,after=after,instruction=ins[0].op_str))
            assert entry[0]['instruction'].endswith('#0') or entry[0]['instruction'].endswith('wzr')
            assert entry[1]['instruction'].endswith('#1')
            report.setdefault('footer_entry',{})[abi]=entry
            report['abis'].append(dict(abi=abi,native_sha256=hashlib.sha256(raw).hexdigest(),driver_slots=expected,parser_heads=markers))
    manifest=json.loads((cfg.reports/'scout-catalog.json').read_text(encoding='utf8'))
    assert manifest['characters']==cards and manifest['rates']=={str(k):v for k,v in RATES.items()}
    assert set(r['id'] for r in cards if r['rarity']==4)==set(OS_IDS)
    cover=cfg.resources/'patched_ui/assets/en/images/lottery/999/29991_scout_top_s.png'
    visuals=json.loads((cfg.reports/'scout-visuals.json').read_text(encoding='utf8'))
    assert hashlib.sha256(cover.read_bytes()).hexdigest()==visuals['cover_sha256']
    assert hashlib.sha256(open(cfg.values['scout_banner'],'rb').read()).hexdigest()==manifest['cover_sha256']
    with Image.open(cover) as im:assert im.size==COVER_SIZE
    with ZipFile(cfg.apk) as z:
        assert [r['path'] for r in visuals['stills']]==still_paths(z)
        size=still_size(z)
        for r in visuals['stills']:
            raw=(cfg.resources/'patched_ui/assets/en'/r['path']).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==r['sha256']
            source=z.read(r['source'])
            assert hashlib.sha256(source).hexdigest()==r['source_sha256']
            with Image.open(io.BytesIO(raw)) as im:assert im.size==size
            expected=io.BytesIO()
            with Image.open(io.BytesIO(source)) as im:
                im.convert('RGB').resize(size,Image.Resampling.LANCZOS).save(expected,format='JPEG',quality=95,subsampling=0)
            assert raw==expected.getvalue(),'Entire source image must be resized without cropping'
        # Cover enlargement must not change the game's presentation layout.
        assert not (cfg.resources/'patched_ui/assets/en/ui/lottery/character_lottery_s.csb').exists()
    original=ROOT/'build/r22-fix5-emulator/resources'
    # On an inherited work directory, no existing Castle asset may change.
    if original.exists():
        for p in original.rglob('*'):
            if p.is_file():
                rel=p.relative_to(original);actual=cfg.resources/rel
                if rel.parts[0]=='patched_assets' and (cfg.resources/'rogue_input'/Path(*rel.parts[1:])).exists():
                    actual=cfg.resources/'rogue_input'/Path(*rel.parts[1:])
                assert actual.read_bytes()==p.read_bytes(),str(p)
    if (cfg.resources/'rogue_input').exists():
        from tools.build.validate_rogue import main as validate_slay
        validate_slay()
    d=Data(unpack((cfg.resources/'patched_ui/assets/en/ui/common/common_lottery_character_information.csb').read_bytes()))
    def txt(t,f):
        p=d.target(t,f);return d.raw[p+4:p+4+d.u32(p)].decode() if p else ''
    def walk(n):
        options=d.target(n,2);w=options
        for _ in range(5):
            try:
                name=txt(w,0)
                if name and len(name)<100 and all(c.isprintable() for c in name):break
            except (UnicodeError,ValueError,struct.error):pass
            w=d.target(w,0)
        if name=='button_testplay':
            assert d.number(w,4,byte=True)==0 and d.number(w,15,byte=True)==0
            assert struct.unpack_from('<2f',d.raw,d.fields(w)[8])==(0,0)
            return 1
        return sum(walk(c) for c in d.vector(n,1))
    assert walk(d.target(d.root,3))==1
    report.update(pool_size=len(cards),cover='user input resized to 680x847; native layout unchanged',still_groups=[9,13,14],castle_baseline='unchanged',trial='hidden',state_version=1,castle_state_version=4)
    (cfg.reports/'scout-static-validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print('PASS: Scout dual-ABI callback slots, 59 assets, cover identity, hidden trial, unchanged Castle baseline; runtime NOT RUN.')

if __name__=='__main__':main()
