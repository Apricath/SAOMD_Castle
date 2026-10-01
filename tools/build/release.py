"""Explicit delivery target; phone builds never apply emulator compatibility."""
from tools.build.config import cfg
TARGET = cfg.values.get('target', 'phone')
if TARGET not in ('phone', 'emulator'):
    raise SystemExit('target must be phone or emulator')
EMULATOR = TARGET == 'emulator'
VERSION = 'r24-fix5-emulator' if EMULATOR else 'r24-fix5'
LABEL = b'MD-R24'
APK_NAME = f'saomd-castle-rebuild-{VERSION}.apk'
