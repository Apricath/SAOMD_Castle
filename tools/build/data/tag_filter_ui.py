"""Castle-only selectors using native Sort/Filter button skins and ListView.

Importing ui regenerates the common local popup assets first. No native
SortPopup callbacks or ordinary roster filter preference keys are retained.
"""
import json,struct,zlib,textwrap
from tools.build.data import ui as u
from tools.build.config import cfg

root=u.append_graph('assets/en/ui/common/common_popup_sort_s.csb')
tree=u.d.target(root,3)
page=u.find_named(tree,'page_2_new')
button=u.find_named(page,'button_chara_name')
label=u.find_named(button,'text_chara_name')
row=u.find_named(page,'panel_select')
listing=u.find_named(page,'list_nodes')
catalog=json.loads((cfg.reports/'tag-catalog.json').read_text(encoding='utf8'))

def node(n,name,children,position,size,tag=0,touch=False,visible=True,pressed=False):
    w=u.widget(n)
    nw=u.clone_widget(w,name,{6:struct.pack('<I',tag),7:struct.pack('<2f',*position),
        9:struct.pack('<2f',0,0),11:struct.pack('<2f',*size),4:bytes([visible]),15:bytes([touch])})
    kind=u.txt(n,0)
    def options(p):
        if p==w:return nw
        child=u.d.target(p,0);refs={0:options(child)}
        if child==w:
            if kind=='Button':
                if pressed:refs[1]=u.ed.old(u.d.target(p,2))
                # ButtonReader applies scale9Size AFTER WidgetOptions.size.
                # Both must agree, including the non-interactive selected skin.
                return u.ed.opaque(p,(0,1,2,3,4,5,6),refs,changes={10:struct.pack('<2f',*size),11:b'\1'})
            if kind in ('Panel','ListView'):
                return u.ed.opaque(p,(0,1,16,17,18) if kind=='ListView' else (0,1),refs)
        return u.ed.opaque(p,(0,),refs)
    return u.ed.opaque(n,(0,1,2,3),{1:u.ed.vector(children),2:options(u.d.target(n,2))})

def text(name,value,xy,size,font=27,color=None):
    w=u.widget(label)
    changes={7:struct.pack('<2f',*xy),9:struct.pack('<2f',.5,.5),11:struct.pack('<2f',*size),4:b'\1',15:b'\0'}
    if color:changes[10]=color
    nw=u.clone_widget(w,name,changes)
    def options(p):
        if p==w:return nw
        child=u.d.target(p,0);refs={0:options(child)}
        if child==w:
            refs[4]=u.ed.blob(value.encode())
            return u.ed.opaque(p,(0,1,2,4),refs,changes={3:struct.pack('<I',font),
                5:struct.pack('<I',int(size[0])),6:struct.pack('<I',int(size[1])),
                7:struct.pack('<I',1),8:struct.pack('<I',1),10:b'\1'})
        return u.ed.opaque(p,(0,),refs)
    return u.ed.opaque(label,(0,1,2,3),{1:u.ed.vector([]),2:options(u.d.target(label,2))})

def control(name,value,x,tag):
    return node(button,name,[text(name+'_label',value,(105,42),(202,75),25)],(x,642),(210,84),tag,True)

choices=[('people',[n for _,n in catalog['people']]),
    ('weapons',['Sword','Dual blades','Rapier','Dagger','Mace','Gun','Bow','Rod','Lance','Shieldblade','Automatic Rifle']),
    ('attributes',['Non-elemental','Fire','Water','Wind','Holy','Dark','Earth']),
    ('rarity',[str(i)+' star' for i in range(1,7)]),
    ('ability',[n for _,n in catalog['abilities']])]
# Native English Filter order and line breaks, independent of localized CSB
# placeholder strings. IDs still follow the catalog; only typography changes.
ability_captions=['Crossing Skill','Reduce\nIncoming Damage','Damage Cancelling\nBarrier',
    'Normal switches can\ntrigger SS3','Stun','Auto Parry','Tracking Circular',
    'Charge Skill','Trap Zone','HP Recovery','MP Recovery','ATK UP','CRIT Rate UP',
    'CRIT\nDamage UP','DEF UP','Attack Speed UP','Movement\nSpeed UP',
    'Enemy\nATK Down','Enemy\nDEF Down','With BGM']
assert [' '.join(s.split()) for s in ability_captions]==choices[-1][1]
for kind,items in choices:
    u.ed=u.CsbEditor(u.d)
    compact=kind!='ability';allow=kind in ('people','weapons','attributes')
    columns=3;width=210;height=84
    rows=[]
    for start in range(0,len(items),columns):
        cells=[]
        for col,i in enumerate(range(start,min(start+columns,len(items)))):
            skin=node(button,'castle_filter_selected_'+str(i),[],(0,0),(width,height),visible=False,pressed=True)
            caption='\n'.join(textwrap.wrap(items[i],width=15,break_long_words=False)) if compact else ability_captions[i]
            # Use the same central anchor as the action buttons. Polarity stays
            # in the persistent heading/hint; no footer pushes names upwards.
            labels=[skin,text('castle_filter_label_'+str(i),caption,(width/2,height/2),(width-4,height-12),25 if compact else 24)]
            x=col*240+19
            cells.append(node(button,'castle_filter_button_'+str(i),labels,(x,3),(width,height),0x43534e00+i,True))
        rows.append(node(row,'castle_filter_row_'+str(start//columns),cells,(0,0),(728,90)))
    children=[node(listing,'castle_filter_list',rows,(10,0),(730,630),touch=True),
        text('castle_filter_status',('ALLOWED ' if allow else 'BANNED ')+kind.upper(),(375,822),(728,42),29),
        text('castle_filter_hint','Selected = ALLOWED to enter.' if allow else 'Selected = BANNED from entry.',(375,772),(720,80),25),
        control('castle_filter_all','Select all',20 if allow else 125,0x43534e40),
        control('castle_filter_none','Clear selection',260 if allow else 415,0x43534e41),
        control('castle_filter_enable','Restriction: OFF',500,0x43534e42)]
    rn=node(u.d.target(u.d.root,3),'castle_filter_content',children,(0,0),(750,850))
    output=u.ed.opaque(u.d.root,(0,1,2,3,4,5),{3:rn})
    raw=u.ed.finish(output)
    path=cfg.resources/'patched_ui/assets/en/ui/quest'/('castle_filter_'+kind+'.csb')
    path.write_bytes(struct.pack('>4sHHII',b'CCZ!',0,2,0,len(raw))+zlib.compress(raw,9))
    print('Native-style Castle selector:',path)
