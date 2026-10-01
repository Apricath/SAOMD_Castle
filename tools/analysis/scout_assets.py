"""Read the untouched APK; never infer resource presence from the edited extraction."""
import hashlib,importlib.util,json,re,sys,zipfile,zlib
from collections import Counter
from pathlib import Path
from tools.build.config import cfg
from tools.build.data import ccz
OUT=cfg.work/'scout'

def unpack(raw):
 if raw[:4]==b'CCZp':return zlib.decompress(ccz.decode_pvr(raw[12:])[4:])
 if raw[:4]==b'CCZ!':return zlib.decompress(raw[16:])
 return raw
def category(name):
 if '/ss/others/character_lottery' in name:return 'character_animation'
 if '/ss/others/equipment_lottery' in name:return 'weapon_animation'
 if '/ss/others/common/lottery_result' in name:return 'result_particles'
 if '/ui/lottery/' in name:return 'scout_ui'
 if any(s in name for s in ['/images/lottery/','/images/lottery_character/','/images/lottery_equipment/']):return 'pool_images'
 if name.endswith('.bin') and any(s in name.lower() for s in ['lottery','scout','gacha']):return 'scout_master_data'
 if '/sound/' in name and ('gacha' in name.lower() or 'lottery' in name.lower()):return 'scout_sound'
 return None
def main():
 OUT.mkdir(exist_ok=True,parents=True);rows=[]
 with zipfile.ZipFile(cfg.apk) as z:
  for i in z.infolist():
   group=category(i.filename)
   if group:
    raw=z.read(i);rows.append(dict(path=i.filename,category=group,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),magic=raw[:12].hex()))
  # Decode the same CCZ wrapper used for both SSBP and texture resources.
  animations={}
  for row in rows:
   if row['path'].endswith('.ssbp'):
    decoded=unpack(z.read(row['path']))
    animations[row['path']]=[s.decode('ascii') for s in re.findall(rb'[A-Za-z_][A-Za-z_0-9/ .-]{3,}',decoded)]
  previews=OUT/'previews';previews.mkdir(exist_ok=True)
  for name in ['back_01.png','back_02_night_a.png','back_03.png','still_1.png','character_lottery.png']:
   decoded=unpack(z.read('assets/en/ss/others/character_lottery_s/'+name))
   if decoded.startswith(b'\x89PNG'): (previews/name).write_bytes(decoded)
 (OUT/'asset-inventory.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
 (OUT/'animation-strings.json').write_text(json.dumps(animations,indent=2),encoding='utf8')
 counts=dict(Counter(r['category'] for r in rows));counts.setdefault('pool_images',0)
 print(json.dumps(counts,indent=2))
 (OUT/'asset-summary.json').write_text(json.dumps(counts,indent=2),encoding='utf8')
if __name__=='__main__':main()
