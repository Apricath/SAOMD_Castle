"""Opt-in ARM32 emulator fixture; never imported by the phone build pipeline.

The original wrapper calls AppActivity.isOnEmulator()Z. Returning false lets
the existing local Android x86/ARM-translation test device reach the game.
Do not use this artifact as a phone release or as evidence of ARM64 behavior.
"""
import struct


def allow_local_emulator(raw: bytes) -> bytes:
    offset = 0x5feb98
    assert raw[:5] == b'\x7fELF\x01', 'Only original ARM32 ELF layout supported'
    assert raw[offset:offset+4] == bytes.fromhex('2de93048'), 'Unexpected wrapper'
    base = 0x5feba6 + struct.unpack_from('<i', raw, 0x5febf8)[0]
    for literal, expected in [(0x5fec00, b'org/cocos2dx/cpp/AppActivity'),
                              (0x5fec04, b'isOnEmulator'), (0x5fec08, b'()Z')]:
        address = base + struct.unpack_from('<i', raw, literal)[0]
        assert raw[address:address+len(expected)+1] == expected+b'\0'
    patched = bytearray(raw)
    patched[offset:offset+4] = bytes.fromhex('00207047')  # movs r0,#0; bx lr
    return bytes(patched)
