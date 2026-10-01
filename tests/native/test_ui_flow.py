"""Inject only native addresses into the production flow header for host tests."""
from pathlib import Path
import re,subprocess
from tools.build.config import cfg, ROOT
p=cfg.host
source=(ROOT/'src/native/castle/ui_flow.h').read_text(encoding='utf8')
transformed,count=re.subn(r'\(gamebase\+([A-Z_]+)\)',r'(resolve(\1))',source)
assert count==18,count
(p/'ui_flow_testcopy.h').write_text('// Generated test-only native resolver injection.\n'+transformed,encoding='utf8')
subprocess.run([str(cfg.gcc),'-O2','-Wall','-Wextra','-Werror','-Wno-unused-function','-I',str(cfg.host),'-I',str(cfg.generated),'-I',str(ROOT/'src/native'),str(ROOT/'tests/native/test_ui_flow.c'),str(ROOT/'src/native/castle/state.c'),str(ROOT/'src/native/castle/rules.c'),'-o',str(p/'test_ui_flow.exe')],check=True)
subprocess.run([str((p/'test_ui_flow.exe').resolve())],check=True)
