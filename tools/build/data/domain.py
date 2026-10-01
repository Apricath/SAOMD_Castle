"""Constants shared by resource generators; never executes historical builders."""
import struct
from tools.build.config import cfg
SOURCE = cfg.apk
CASTLES = {480101, 480201, 480301, 480401, 480501, 480601,
           485101, 485201, 485301, 485401, 485601, 485701}

def f32(value):
    return struct.unpack('<I', struct.pack('<f', value))[0]
