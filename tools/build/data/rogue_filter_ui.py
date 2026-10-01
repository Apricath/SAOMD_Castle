"""An initially hidden third control in the native Filter row; Slay enables it."""
import struct,zlib
from tools.build.data import ui as u
from tools.build.config import cfg

root=u.append_graph('assets/en/ui/common/common_popup_sort_s.csb')
tree=u.d.target(root,3);u.ed=u.CsbEditor(u.d)

def extra(button):
    w=u.widget(button)
    nw=u.clone_widget(w,'slay_available_button',{7:struct.pack('<2f',610,50),4:b'\0',6:struct.pack('<I',0x534c4600)})
    labels=[]
    for i,n in enumerate(u.d.vector(button,1)):
        if u.txt(n,0)=='Text':
            lw=u.widget(n);neww=u.clone_widget(lw,'slay_available_label', {7:struct.pack('<2f',105,42),9:struct.pack('<2f',.5,.5),11:struct.pack('<2f',206,78)})
            def options(p):
                if p==lw:return neww
                child=u.d.target(p,0);refs={0:options(child)}
                if child==lw:
                    refs[4]=u.ed.blob(b'Available\nonly: OFF')
                    return u.ed.opaque(p,(0,1,2,4),refs,changes={3:struct.pack('<I',24),5:struct.pack('<I',206),6:struct.pack('<I',78),7:struct.pack('<I',1),8:struct.pack('<I',1),10:b'\1'})
                return u.ed.opaque(p,(0,),refs)
            labels.append(u.ed.opaque(n,(0,1,2,3),{1:u.ed.vector([]),2:options(u.d.target(n,2))}))
        else:labels.append(u.ed.old(n))
    return u.ed.opaque(button,(0,1,2,3),{1:u.ed.vector(labels),2:u.clone_options(u.d.target(button,2),w,nw,button=True)})

def walk(n):
    children=[walk(c) for c in u.d.vector(n,1)]
    if u.txt(u.widget(n),0)=='panel_select':children.append(extra(u.find_named(n,'button_select_all')))
    return u.ed.opaque(n,(0,1,2,3),{1:u.ed.vector(children)})

raw=u.ed.finish(u.ed.opaque(root,(0,1,2,3,4,5),{3:walk(tree)}))
path=cfg.resources/'patched_ui/assets/en/ui/common/common_popup_sort_s.csb';path.parent.mkdir(parents=True,exist_ok=True)
path.write_bytes(struct.pack('>4sHHII',b'CCZ!',0,2,0,len(raw))+zlib.compress(raw,9))
print('Slay optional third native Filter button:',path)
