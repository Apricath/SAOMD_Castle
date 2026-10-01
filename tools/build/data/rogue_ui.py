"""Slay-specific HUD and reward portraits using original Cocos widgets."""
import json,struct,zlib
from tools.build.config import cfg
from tools.build.data import ui as u

def main():
    cardroot=u.append_graph('assets/en/ui/common/common_character_widget_s.csb')
    image=u.find_named(u.d.target(cardroot,3),'image_character')
    root=u.d.target(u.d.root,3)
    out=cfg.resources/'patched_ui/assets/en/ui/rogue';out.mkdir(parents=True,exist_ok=True)
    def write(name,children,size):
        w=u.widget(root);nw=u.clone_widget(w,'slay_content',{7:struct.pack('<2f',0,0),9:struct.pack('<2f',0,0),11:struct.pack('<2f',*size),4:b'\1',15:b'\0'})
        node=u.ed.opaque(root,(0,1,2,3),{1:u.ed.vector(children),2:u.clone_options(u.d.target(root,2),w,nw)})
        data=u.ed.finish(u.ed.opaque(u.d.root,(0,1,2,3,4,5),{3:node}))
        (out/name).write_bytes(struct.pack('>4sHHII',b'CCZ!',0,2,0,len(data))+zlib.compress(data,9))
    u.ed=u.CsbEditor(u.d)
    label=u.menu_label(u.confirm_label,'slay_hud_time','Run 0:00.0',(375,1210),(440,48),bytes([255,255,255,255]))
    write('hud.csb',[label],(750,1334))
    u.ed=u.CsbEditor(u.d)
    label=u.menu_label(u.confirm_label,'castle_menu_message','All three characters received',(375,365),(710,115))
    write('rewards.csb',[label],(750,470))
    rows=json.loads((cfg.reports/'rogue-catalog.json').read_text(encoding='utf8'))['characters']
    for c in rows:
        u.ed=u.CsbEditor(u.d)
        w=u.widget(image);nw=u.clone_widget(w,'slay_portrait',{7:struct.pack('<2f',0,175),8:struct.pack('<2f',.7,.7),9:struct.pack('<2f',.5,.5),4:b'\1',15:b'\0'})
        resource=u.ed.table({2:(0,4)},{0:u.ed.blob(f"images/unit/thumbnail/256/thumbnail_{c['id']}.png".encode()),1:u.ed.blob(b'')})
        def options(p):
            if p==w:return nw
            child=u.d.target(p,0);refs={0:options(child)}
            if child==w:refs[1]=resource
            return u.ed.opaque(p,(0,1) if child==w else (0,),refs)
        portrait=u.ed.opaque(image,(0,1,2,3),{1:u.ed.vector([]),2:options(u.d.target(image,2))})
        label=u.menu_label(u.confirm_label,'slay_reward_caption',str(c['rarity'])+' STAR\n'+c['name'],(0,20),(215,110))
        write(str(c['id'])+'.csb',[portrait,label],(215,290))
    print('Slay HUD / three-reward content /',len(rows),'portrait widgets')

if __name__=='__main__':main()
