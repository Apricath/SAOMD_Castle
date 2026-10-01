"""The local client's XXTEA string format (including its length word)."""
import struct

KEY = bytes.fromhex('46d14679c27d9ef6106e5716f4178464')
MASK = 0xffffffff
DELTA = 0x9e3779b9


def mx(z, y, total, p, e, key):
    return (((z >> 5 ^ y << 2) + (y >> 3 ^ z << 4)) ^
            ((total ^ y) + (key[p & 3 ^ e] ^ z))) & MASK


def encrypt(text):
    raw = text.encode('utf-8') + b'\0'
    size = len(raw)
    raw += b'\0' * (-size % 4)
    v = list(struct.unpack('<'+'I'*(len(raw)//4), raw)) + [size]
    key = struct.unpack('<4I', KEY)
    n, total, z = len(v)-1, 0, v[-1]
    for _ in range(6+52//len(v)):
        total = (total+DELTA) & MASK
        e = total >> 2 & 3
        for p in range(n):
            y = v[p+1]
            v[p] = (v[p]+mx(z, y, total, p, e, key)) & MASK
            z = v[p]
        v[n] = (v[n]+mx(z, v[0], total, n, e, key)) & MASK
        z = v[n]
    return struct.pack('<'+'I'*len(v), *v)


def decrypt(raw):
    v = list(struct.unpack('<'+'I'*(len(raw)//4), raw))
    key = struct.unpack('<4I', KEY)
    n, y = len(v)-1, v[0]
    total = ((6+52//len(v))*DELTA) & MASK
    while total:
        e = total >> 2 & 3
        for p in range(n, 0, -1):
            v[p] = (v[p]-mx(v[p-1], y, total, p, e, key)) & MASK
            y = v[p]
        v[0] = (v[0]-mx(v[n], y, total, 0, e, key)) & MASK
        y = v[0]
        total = (total-DELTA) & MASK
    out = struct.pack('<'+'I'*len(v), *v)
    return out[:v[-1]].rstrip(b'\0').decode('utf-8')


def text(data, table, field):
    at = data.target(table, field)
    return decrypt(data.raw[at+4:at+4+data.u32(at)]) if at is not None else ''
