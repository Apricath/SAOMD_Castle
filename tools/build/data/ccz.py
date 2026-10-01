"""Cocos CCZp payload decoder, independent of the user-modified unpacked tree.

Implements the client's 1024-word key schedule and sparse XOR layout. The
existing local CCZ Decrypter is a comparison oracle, not a build dependency.
"""
import struct

def decode_pvr(data):
    key = [0xE32532DD, 0xD316D5ED, 0x365D36CC, 0xCB878271]
    words = [0] * 1024
    total = 0
    z = 0
    for _ in range(6):
        total = (total + 0x9E3779B9) & 0xffffffff
        e = (total >> 2) & 3
        for p in range(1024):
            y = words[(p + 1) % 1024]
            mix = (((y << 2) ^ (z >> 5)) + ((y >> 3) ^ (z << 4))) ^ ((key[(p & 3) ^ e] ^ z) + (y ^ total))
            z = words[p] = (words[p] + mix) & 0xffffffff
    n = len(data) // 4
    values = list(struct.unpack('<%dI' % n, data[:n * 4]))
    positions = list(range(min(n, 512))) + list(range(512, n, 64))
    for k, i in enumerate(positions):
        values[i] ^= words[k % 1024]
    return struct.pack('<%dI' % n, *values) + data[n * 4:]
