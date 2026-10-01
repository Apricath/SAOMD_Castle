"""Remove the retired analytics registration task, not gameplay networking."""
import struct,hashlib,zlib,zipfile,json
from pathlib import Path
from tools.build.config import cfg
def methods(raw):
 def u(at):return struct.unpack_from('<I',raw,at)[0]
 def leb(at):
  result=shift=0
  while True:
   b=raw[at];at+=1;result|=(b&127)<<shift
   if b<128:return result,at
   shift+=7
 def string(at):
  _,at=leb(at);return raw[at:raw.index(0,at)].decode('utf8',errors='replace')
 strings=[string(u(u(60)+4*i)) for i in range(u(56))]
 types=[strings[u(u(68)+4*i)] for i in range(u(64))]
 entries=[]
 for i in range(u(88)):
  cls,proto,name=struct.unpack_from('<HHI',raw,u(92)+8*i)
  ret=u(u(76)+12*proto+4);params=u(u(76)+12*proto+8)
  args=[] if not params else [types[struct.unpack_from('<H',raw,params+4+2*j)[0]] for j in range(u(params))]
  entries.append((types[cls],strings[name],'('+''.join(args)+')'+types[ret]))
 for i in range(u(96)):
  at=u(u(100)+32*i+24)
  if not at:continue
  counts=[]
  for j in range(4):v,at=leb(at);counts.append(v)
  for j in range(counts[0]+counts[1]):_,at=leb(at);_,at=leb(at)
  for count in counts[2:]:
   idx=0
   for j in range(count):
    delta,at=leb(at);idx+=delta;flags,at=leb(at);code,at=leb(at)
    yield (*entries[idx],flags,code)
def patch(raw):
 out=bytearray(raw);found=[]
 for cls,name,proto,flags,code in methods(raw):
  if (cls,name,proto)==('Lcom/growthbeat/Growthbeat$1;','run','()V'):
   assert code and struct.unpack_from('<I',raw,code+12)[0]>1
   before=raw[code+16:code+22]
   assert before[:2]==b'\x71\x00' # invoke-static occupies THREE code units
   # Preserve instruction boundaries: operand words are not valid opcodes.
   out[code+16:code+22]=b'\x0e\x00\x00\x00\x00\x00'
   found.append({'class':cls,'method':name,'prototype':proto,'code_offset':code,'before':before.hex(),'after':'0e0000000000'})
 assert len(found)==1,found
 out[12:32]=hashlib.sha1(out[32:]).digest();struct.pack_into('<I',out,8,zlib.adler32(out[12:])&0xffffffff)
 return bytes(out),found
if __name__=='__main__':
 raw=zipfile.ZipFile(cfg.apk).read('classes.dex');out,report=patch(raw)
 (cfg.reports/'analytics_patch.json').write_text(json.dumps(report,indent=2))
 print(report)
