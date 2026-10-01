"""Run host tests only; no Android execution."""
import subprocess,tempfile
from tools.build.config import cfg, ROOT
from tools.build.run import run

def main():
    cfg.prepare()
    base=[str(cfg.gcc),'-O2','-Wall','-Wextra','-Werror','-I',str(cfg.generated),'-I',str(ROOT/'src/native')]
    state=ROOT/'src/native/castle/state.c'
    rules=ROOT/'src/native/castle/rules.c'
    subprocess.run(base+['-shared',str(state),str(rules),'-o',str(cfg.host/'state-host.dll')],check=True)
    run('tests.native.test_flow_state')
    run('tests.native.test_rules')
    run('tests.native.test_migration_backup')
    run('tests.native.test_test_slot')
    subprocess.run([str(cfg.javac),'-d',str(cfg.host),str(ROOT/'src/java/org/cocos2dx/cpp/CastleSlots.java'),str(ROOT/'tests/native/CastleSlotsTest.java')],check=True)
    with tempfile.TemporaryDirectory(prefix='castle-slots-',dir=cfg.host) as folder:
        result=subprocess.run([str(cfg.java),'-cp',str(cfg.host),'CastleSlotsTest',folder],capture_output=True,check=True)
        (cfg.reports/'slot-storage-test.log').write_bytes(result.stdout+result.stderr)
        print(result.stdout.decode('utf8'))
    run('tests.native.test_ui_flow')
    run('tests.native.test_menu_resources')
    run('tests.native.test_filter_resources')
    run('tests.native.test_rogue_resources')
    run('tests.native.test_rogue_filter_ui')
    run('tests.native.test_rogue_availability')
    run('tests.native.test_castle_entries')
    run('tests.native.test_profile')
    scout_exe=cfg.host/'scout-test.exe'
    subprocess.run(base+[str(ROOT/'tests/native/test_scout.c'),str(ROOT/'src/native/scout/scout.c'),'-o',str(scout_exe)],check=True)
    with tempfile.TemporaryDirectory(prefix='scout-',dir=cfg.host) as folder:
        r=subprocess.run([str(scout_exe),str(__import__('pathlib').Path(folder)/'state.bin')],capture_output=True,check=True)
        (cfg.reports/'scout-test.log').write_bytes(r.stdout+r.stderr)
        print(r.stdout.decode('utf8'))
    run('tests.native.test_boss_ai')
    run('tests.native.test_boss_hp')
    run('tests.native.test_boss_r21')
    run('tests.native.test_boss_arena')
    rogue=ROOT/'src/native/rogue/rogue.c'
    for name,source,extras in [('filter-draft','tests/native/test_filter_draft.c',[str(rules)]),('battle-rules','tests/native/test_battle_rules.c',[str(rules),str(rogue)]),('tag-facts','tests/native/test_tag_facts.c',[]),('menu-callback','tests/native/test_menu_callback.c',[]),('position','tests/native/test_position.c',[]),('adapter','tests/native/test_adapter.c',[str(state),str(rules)])]:
        exe=cfg.host/(name+'.exe')
        subprocess.run(base+['-Wno-unused-function',str(ROOT/source),*extras,'-o',str(exe)],check=True)
        r=subprocess.run([str(exe)],capture_output=True,check=True)
        (cfg.reports/(name+'-test.log')).write_bytes(r.stdout+r.stderr)
        print(r.stdout.decode('utf8'))
    exe=cfg.host/'rogue-test.exe'
    subprocess.run(base+[str(ROOT/'tests/native/test_rogue.c'),str(rogue),str(rules),'-o',str(exe)],check=True)
    with tempfile.TemporaryDirectory(prefix='slay-',dir=cfg.host) as folder:
        r=subprocess.run([str(exe),str(__import__('pathlib').Path(folder)/'state.bin')],capture_output=True,check=True)
        (cfg.reports/'rogue-test.log').write_bytes(r.stdout+r.stderr)
        print(r.stdout.decode('utf8'))

if __name__=='__main__':
    main()
