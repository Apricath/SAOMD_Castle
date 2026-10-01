"""Retain native Scout character information, but hide its unsupported trial.

The pool's identically named button opens Characters & Info and is preserved.
"""
import struct,zlib
from tools.build.data import ui as u
from tools.build.config import cfg

def main():
    name='assets/en/ui/common/common_lottery_character_information.csb'
    root=u.append_graph(name);u.ed=u.CsbEditor(u.d)
    changed=[]
    def walk(n):
        children=[walk(c) for c in u.d.vector(n,1)]
        w=u.widget(n);label=u.txt(w,0)
        refs={1:u.ed.vector(children)}
        if label=='button_testplay':
            # Native code retains this node and may call setVisible on it.
            # A zero-sized transform keeps its touch area inaccessible too.
            nw=u.clone_widget(w,label,{4:b'\0',15:b'\0',8:struct.pack('<2f',0,0)})
            refs[2]=u.clone_options(u.d.target(n,2),w,nw,button=True)
            changed.append(label)
        return u.ed.opaque(n,(0,1,2,3),refs)
    node=walk(u.d.target(root,3));assert changed==['button_testplay']
    out=u.ed.finish(u.ed.opaque(root,(0,1,2,3,4,5),{3:node}))
    p=cfg.resources/'patched_ui'/name;p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(struct.pack('>4sHHII',b'CCZ!',0,2,0,len(out))+zlib.compress(out,9))
    print('Native character information retained; unsupported Skill Trial hidden.')

if __name__=='__main__':main()
