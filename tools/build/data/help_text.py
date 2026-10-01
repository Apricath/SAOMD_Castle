"""Replace the missing-image Castle help with the agreed offline rules."""
from tools.build.config import cfg, ROOT as PROJECT
import struct,sys,zipfile
from pathlib import Path
HERE = cfg.resources
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.crypto import text,encrypt

RULES='''OFFLINE CASTLE RULES

Each 20-floor section has its own saved progress.
Clear a short segment to reach the next checkpoint.
Clear each section before entering the one above.
At checkpoints, you can choose a new party.

TWO ENTRIES PER CHARACTER CARD
Every card in your party spends one use on entry,
even if you never switch to that character.
Different card / element variants count separately.
Retreating, losing, or closing the game after entry
does not return the spent use.

SURVIVAL
Living characters start the next segment at full HP.
Dead characters stay dead through all remaining
floors and attempts in the same 20-floor section.
Retreating cannot revive a dead character.

RETRY AND RESET
After a defeat or retreat, retry the current segment.
Completed checkpoints are kept.
Use the red Entrance / Teleport Gate button to
reset the selected 20-floor section. This restores
all card uses and survival, and restarts its progress.
Later sections remain locked until earlier ones clear.
Use Reset Castle to erase ALL progress and card
restrictions in this Castle and start at Floor 1.
A confirmation is required; other Castles are kept.

ENEMIES AND INFO
Only the final floor of a DANGER segment has bosses.
Earlier floors contain ordinary enemies.
Enemies follow the original Info elements and
weapon weaknesses. Original Info is preserved.
Floors 60 and 100 use the event banner bosses.

Encounters are reconstructed for offline play;
their difficulty may differ from the original event.'''
with zipfile.ZipFile(cfg.apk) as z:d=Data(z.read('assets/en/data/how_to_play.bin'))
raw=bytearray(d.raw);changed=0
for group in d.vector(d.root,0):
 for row in d.vector(group,2):
  if text(d,row,2)!='Floor Clearing Event':continue
  indented='\n'.join('\u3000'+line for line in RULES.splitlines())
  value="<panel><body_text y='800.0f' font_size='24'>"+indented+"</body_text></panel>"
  encoded=encrypt(value);raw.extend(b'\0'*(-len(raw)%4));target=len(raw)
  raw.extend(struct.pack('<I',len(encoded))+encoded+b'\0')
  field=d.fields(row)[3];struct.pack_into('<I',raw,field,target-field);changed+=1
assert changed==1
(HERE/'patched_assets/how_to_play.bin').write_bytes(raw)
(HERE/'castle_rules.txt').write_text(RULES,encoding='utf8')
print('Updated offline Castle help without missing image references.')
