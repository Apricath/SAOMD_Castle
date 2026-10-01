"""Load this Windows user's local DPAPI signing values into this process only.

The encrypted file lives beside the local config, is ignored by Git, and never
contains a signing key. Existing environment values take precedence.
"""
import ctypes
import json
import os
from pathlib import Path
from ctypes import wintypes

class Blob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]

def dpapi(raw,protect=False):
    if os.name!='nt':raise RuntimeError('Local signing credentials require the same Windows user')
    source=ctypes.create_string_buffer(raw);incoming=Blob(len(raw),ctypes.cast(source,ctypes.POINTER(ctypes.c_ubyte)));out=Blob()
    api=ctypes.WinDLL('crypt32',use_last_error=True)
    method=api.CryptProtectData if protect else api.CryptUnprotectData
    method.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    method.restype=wintypes.BOOL
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
    try:
        if not method(ctypes.byref(incoming),None,None,None,None,1,ctypes.byref(out)):
            raise RuntimeError('Windows DPAPI operation failed (code %d)'%ctypes.get_last_error())
        return ctypes.string_at(out.data,out.size)
    finally:
        ctypes.memset(source,0,len(raw))
        if out.data:
            ctypes.memset(out.data,0,out.size);kernel.LocalFree(out.data)

def load_signing_environment(config):
    names=[config.values[k] for k in ('store_password_env','key_password_env')]
    missing=[n for n in names if not os.environ.get(n)]
    path=config.filename.with_name('signing.dpapi.json')
    if not missing or not path.exists():return []
    try:
        values=json.loads(path.read_text(encoding='utf-8-sig'))
        decoded={name:dpapi(bytes.fromhex(values[name])).decode('utf-16-le') for name in missing}
        if not all(decoded.values()):raise ValueError('Empty credential')
    except Exception:
        raise SystemExit('Cannot load local DPAPI signing credentials; use the owning Windows user or restore signing environment') from None
    os.environ.update(decoded)
    return missing
