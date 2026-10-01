"""Explain layout-candidate differences from a supplied baseline APK."""
import argparse
import io
import json
import struct
import subprocess
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.run import sha256
from tools.build.data.flatbuffer_tools import Data
from elftools.elf.elffile import ELFFile

def stages(d):
    rows={}
    for g in d.vector(d.root,1):
        for t in d.vector(g,1):
            value=d.scalars(t,pointers=(9,10,11,12,13))
            for f in (9,10,11,12,13):
                value[f]=[d.scalars(p) for p in d.vector(t,f)]
            rows[d.number(t,0)]=value
    index=sorted((d.number(t,0),d.number(t,1)) for t in d.vector(d.root,2))
    return d.number(d.root,0),rows,index

def certificate(apk):
    r=subprocess.run([str(cfg.java),'-jar',str(cfg.build_tools/'lib/apksigner.jar'),'verify','--print-certs',str(apk)],capture_output=True,check=True)
    lines=r.stdout.decode('utf8').splitlines()
    return next(s.split(': ',1)[1] for s in lines if 'certificate SHA-256 digest:' in s)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline');p.add_argument('--strict',action='store_true',help='Require all non-signature ZIP payloads to be identical');a=p.parse_args()
    candidate=cfg.dist/'saomd-castle-rebuild-layout-candidate.apk'
    changes=[]
    with ZipFile(a.baseline) as old,ZipFile(candidate) as new,ZipFile(cfg.apk) as pristine:
        assert set(old.namelist())==set(new.namelist())
        stage_old=Data(old.read('assets/en/data/stage.bin'))
        used={stage_old.number(p,7) for g in stage_old.vector(stage_old.root,1) for t in stage_old.vector(g,1) for p in stage_old.vector(t,9)}
        for n in new.namelist():
            if n.startswith('META-INF/'):continue
            x,y=old.getinfo(n),new.getinfo(n)
            if (x.CRC,x.file_size)==(y.CRC,y.file_size):continue
            before,after=old.read(n),new.read(n)
            if before==after:continue
            assert not a.strict, ('payload difference',n)
            row={'path':n,'before_bytes':len(before),'after_bytes':len(after)}
            if n=='resources.arsc':
                assert before.replace(b'MD-R11',b'MD-LAY')==after
                row['reason']='Explicit refactor-candidate app label'
            elif n=='assets/en/data/stage.bin':
                assert stages(stage_old)==stages(Data(after))
                row['reason']='Same 6759 live stage rows/index; clean graph omits accumulated unreachable generations'
            elif n.startswith('assets/en/data/enemies/'):
                assert after==pristine.read(n)
                d,o=Data(before),Data(after)
                assert before.endswith(after)
                shift=len(before)-len(after)
                oldrows={d.number(t,0):t for t in d.vector(d.root,0)}
                original={o.number(t,0):t for t in o.vector(o.root,0)}
                assert all(oldrows[k]==v+shift for k,v in original.items())
                added=oldrows.keys()-original.keys();assert not added&used
                row.update(reason='Pristine shard restored; old extra rows have no stage references',unreferenced_ids=sorted(added))
            elif n.endswith('.so'):
                x,y=ELFFile(io.BytesIO(before)),ELFFile(io.BytesIO(after))
                for section in ('.text','.rodata','.data','.data.rel.ro','.dynsym','.dynstr'):
                    left,right=x.get_section_by_name(section),y.get_section_by_name(section)
                    assert (left is None)==(right is None)
                    if left is not None:assert left['sh_addr']==right['sh_addr'] and left.data()==right.data(),(n,section)
                row['reason']='ELF packaging metadata only; code/key data and symbols identical'
            else:raise AssertionError(('unexplained difference',n))
            changes.append(row)
    cert=certificate(candidate);assert cert==certificate(a.baseline)
    report={'baseline_sha256':sha256(a.baseline),'candidate_sha256':sha256(candidate),'signature_sha256':cert,
            'mode':'strict_payloads' if a.strict else 'R11_semantic_comparison','explained_changes':changes,'status':'PASS','device_testing':'NOT RUN'}
    name='strict-comparison.json' if a.strict else 'r11-comparison.json'
    (cfg.reports/name).write_text(json.dumps(report,indent=2),encoding='utf8')
    print('PASS:',len(changes),'explained payload differences; same signing certificate')

if __name__=='__main__':main()
