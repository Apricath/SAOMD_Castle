"""Preserve original ZIP payloads, replace only patched assets and clone identity."""
import copy
import hashlib
import json
import struct
import zlib
import zipfile
from pathlib import Path
from tools.build.config import cfg
SOURCE=cfg.apk
OUTPUT=cfg.resources/'patched_assets'

OLD_PACKAGE = b'com.bandainamcoent.saomdeu'
NEW_PACKAGE = b'com.bandainamcoent.saomdcr'


def package(version='r1', label=b'MD-CR1', extra_changes=None):
    assert len(OLD_PACKAGE) == len(NEW_PACKAGE)
    # Python uses a conservative 2 GiB threshold; APK readers require ordinary
    # ZIP records. This APK is below ZIP's actual 4 GiB unsigned-field limit.
    zipfile.ZIP64_LIMIT = (1 << 32)-1
    assert SOURCE.stat().st_size < zipfile.ZIP64_LIMIT-16*1024*1024
    destination = cfg.dist/f'saomd-castle-rebuild-{version}-unsigned.apk'
    destination.parent.mkdir(parents=True, exist_ok=True)
    changes = {'assets/en/data/'+p.relative_to(OUTPUT).as_posix(): p.read_bytes() for p in OUTPUT.rglob('*.bin')}
    changes.update(extra_changes or {})
    with zipfile.ZipFile(SOURCE) as source:
        manifest = changes.get('AndroidManifest.xml', source.read('AndroidManifest.xml'))
        old16, new16 = OLD_PACKAGE.decode().encode('utf-16le'), NEW_PACKAGE.decode().encode('utf-16le')
        assert manifest.count(old16) == 4
        changes['AndroidManifest.xml'] = manifest.replace(old16, new16)
        dex = bytearray(changes.get('classes.dex',source.read('classes.dex')))
        assert dex.count(OLD_PACKAGE) == 1
        dex = dex.replace(OLD_PACKAGE, NEW_PACKAGE)
        dex[12:32] = hashlib.sha1(dex[32:]).digest()
        struct.pack_into('<I', dex, 8, zlib.adler32(dex[12:]) & 0xffffffff)
        changes['classes.dex'] = bytes(dex)
        resources = source.read('resources.arsc')
        assert resources.count(b'SAO MD') == 1
        assert len(label) == 6
        changes['resources.arsc'] = resources.replace(b'SAO MD', label)
        with SOURCE.open('rb') as original, zipfile.ZipFile(destination, 'w', allowZip64=False) as out:
            for item in source.infolist():
                if item.filename in ['META-INF/CERT.SF', 'META-INF/CERT.RSA', 'META-INF/MANIFEST.MF']:
                    continue
                entry = copy.copy(item)
                if item.filename in changes:
                    out.writestr(entry, changes[item.filename])
                    continue
                assert not item.flag_bits & 8, 'Unexpected ZIP data descriptor'
                original.seek(item.header_offset)
                header = original.read(30)
                assert header[:4] == b'PK\x03\x04'
                name_len, extra_len = struct.unpack_from('<HH', header, 26)
                entry.header_offset = out.fp.tell()
                out.fp.write(header)
                remain = name_len+extra_len+item.compress_size
                while remain:
                    chunk = original.read(min(remain, 4*1024*1024))
                    assert chunk
                    out.fp.write(chunk)
                    remain -= len(chunk)
                out.filelist.append(entry)
                out.NameToInfo[entry.filename] = entry
                out.start_dir = out.fp.tell()
                out._didModify = True
            for name, data in changes.items():
                if name not in source.namelist():
                    out.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(destination) as result, zipfile.ZipFile(SOURCE) as source:
        for item in result.infolist():
            if item.filename in changes:
                assert result.read(item.filename) == changes[item.filename]
            else:
                previous = source.getinfo(item.filename)
                assert (item.CRC, item.file_size, item.compress_size) == (previous.CRC, previous.file_size, previous.compress_size)
    print(json.dumps({'unsigned_apk': str(destination), 'new_package': NEW_PACKAGE.decode(),
                      'app_label': label.decode(), 'changed_entries': sorted(changes),
                      'original_app_and_save': 'separate package; not overwritten'}, indent=2))


if __name__ == '__main__':
    package()
