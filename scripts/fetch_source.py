#!/usr/bin/env python3
"""Download Federal Reserve packages locally; never auto-publish raw archives."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import tempfile
import urllib.request
import zipfile

SOURCES = {
    'D01': ('https://www.federalreserve.gov/econres/files/frbus_package.zip', 'frbus_package.zip'),
    'D02': ('https://www.federalreserve.gov/econres/files/pyfrbus.zip', 'pyfrbus.zip'),
    'D03': ('https://www.federalreserve.gov/econres/files/data_only_package.zip', 'data_only_package.zip'),
}

def inspect_zip(path):
    with zipfile.ZipFile(path) as z:
        if not z.namelist():
            raise ValueError('empty ZIP')
        bad = z.testzip()
        if bad:
            raise ValueError('CRC mismatch: ' + bad)
        return len(z.namelist())

def sha256_file(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def fetch(source_id, root):
    url, filename = SOURCES[source_id]
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    directory = root / source_id / stamp
    directory.mkdir(parents=True, exist_ok=False)
    part = directory / (filename + '.part')
    final = directory / filename
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'RegionProjectResearch/0.1'})
        with urllib.request.urlopen(req, timeout=60) as response, part.open('wb') as out:
            if response.status != 200 or not response.geturl().startswith('https://www.federalreserve.gov/'):
                raise ValueError('unexpected HTTP status or redirect')
            total = 0
            for block in iter(lambda: response.read(1024 * 1024), b''):
                total += len(block)
                if total > 512 * 1024 * 1024:
                    raise ValueError('download exceeds safety limit')
                out.write(block)
            metadata = {'id': source_id, 'source_url': url, 'resolved_url': response.geturl(),
                        'fetched_utc': stamp, 'http_status': response.status,
                        'etag': response.headers.get('ETag'), 'last_modified': response.headers.get('Last-Modified'),
                        'content_type': response.headers.get('Content-Type'), 'bytes': total}
        metadata.update({'sha256': sha256_file(part), 'zip_entries': inspect_zip(part),
                         'status': 'DOWNLOADED', 'redistribution': 'REVIEW_REQUIRED'})
        part.rename(final)
        (directory / 'receipt.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(metadata))
    except Exception:
        part.unlink(missing_ok=True)
        raise

def self_test():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        p = root / 'test.zip'
        with zipfile.ZipFile(p, 'w') as z:
            z.writestr('fixture.txt', 'test')
        assert inspect_zip(p) == 1
        assert re.fullmatch('[0-9a-f]{64}', sha256_file(p))
        invalid = root / 'invalid.zip'
        invalid.write_bytes(b'<html>error</html>')
        try:
            inspect_zip(invalid)
        except zipfile.BadZipFile:
            pass
        else:
            raise AssertionError('HTML response should fail ZIP validation')
    print('PASS: SHA-256, ZIP integrity, invalid ZIP rejection (local fixture only)')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('ids', nargs='*', choices=list(SOURCES))
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        if not args.ids:
            parser.error('specify source IDs')
        root = Path('data/raw')
        for source_id in args.ids:
            fetch(source_id, root)
