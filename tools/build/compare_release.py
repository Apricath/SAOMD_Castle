"""Compare decompressed APK payloads without installing or modifying either APK."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile


def hash_stream(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(block)
    return digest.hexdigest()


def file_hash(path):
    with path.open('rb') as stream:
        return hash_stream(stream)


def is_signature(name):
    return bool(re.fullmatch(r'META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))', name, re.I))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--include-signatures', action='store_true',
                        help='Also compare v1 signature entries; requires the same signing identity')
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    if args.report.resolve() in (args.baseline.resolve(), args.candidate.resolve()):
        parser.error('Report cannot overwrite an input APK')
    differences = []
    metadata_differences = 0
    baseline_tree, candidate_tree = hashlib.sha256(), hashlib.sha256()
    with ZipFile(args.baseline) as baseline, ZipFile(args.candidate) as candidate:
        left_all, right_all = baseline.namelist(), candidate.namelist()
        if len(left_all) != len(set(left_all)) or len(right_all) != len(set(right_all)):
            raise SystemExit('Duplicate ZIP entries; ambiguous payload comparison rejected')
        keep = lambda name: args.include_signatures or not is_signature(name)
        left, right = set(filter(keep, left_all)), set(filter(keep, right_all))
        missing, added = sorted(left - right), sorted(right - left)
        common = sorted(left & right)
        for index, name in enumerate(common, 1):
            with baseline.open(name) as stream:
                before = hash_stream(stream)
            with candidate.open(name) as stream:
                after = hash_stream(stream)
            # UTF-8 path, NUL separator, binary SHA-256; entries sorted by Unicode path.
            baseline_tree.update(name.encode('utf-8') + b'\0' + bytes.fromhex(before))
            candidate_tree.update(name.encode('utf-8') + b'\0' + bytes.fromhex(after))
            if before != after:
                differences.append(dict(path=name, baseline_sha256=before, candidate_sha256=after))
            a, b = baseline.getinfo(name), candidate.getinfo(name)
            fields = ('date_time', 'compress_type', 'compress_size', 'extra', 'comment', 'external_attr')
            metadata_differences += any(getattr(a, field) != getattr(b, field) for field in fields)
            if index % 5000 == 0:
                print(f'Compared {index}/{len(common)} entries', flush=True)
        report = dict(status='PASS' if not (missing or added or differences) else 'FAIL',
                      baseline_apk_sha256=file_hash(args.baseline),
                      candidate_apk_sha256=file_hash(args.candidate),
                      baseline_apk_bytes=args.baseline.stat().st_size,
                      candidate_apk_bytes=args.candidate.stat().st_size,
                      baseline_entry_count=len(left_all), candidate_entry_count=len(right_all),
                      compared_entries=len(common), include_v1_signatures=args.include_signatures,
                      excluded_baseline_entries=len(left_all)-len(left),
                      excluded_candidate_entries=len(right_all)-len(right),
                      missing_entries=missing, added_entries=added, payload_differences=differences,
                      baseline_payload_tree_sha256=baseline_tree.hexdigest(),
                      candidate_payload_tree_sha256=candidate_tree.hexdigest(),
                      entries_with_zip_metadata_differences=metadata_differences,
                      note='Payload equality does not require identical compression, ZIP metadata or APK v2/v3 signing blocks.',
                      device_testing='NOT RUN')
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(f"{report['status']}: {len(common)} payloads, {len(differences)} changed; {args.report}")
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
