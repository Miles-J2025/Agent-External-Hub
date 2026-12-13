"""Verify a checkout and/or downloaded r1 assets with Python's standard library."""
import argparse
from pathlib import Path
import json
import hashlib
import zipfile

ROOT=Path(__file__).resolve().parent


def test(entry,data):
    if len(data)!=entry['bytes'] or hashlib.sha256(data).hexdigest()!=entry['sha256']:
        raise ValueError('Wrong version or damaged file: '+entry['path'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--downloads',type=Path,help='directory with all three unmodified published assets')
    parser.add_argument('--assets-only',action='store_true')
    a=parser.parse_args()
    if a.assets_only and not a.downloads:parser.error('--downloads is required')
    m=json.loads((ROOT/'manifest.json').read_text(encoding='utf8'))
    if not a.assets_only:
        for record in m['files']:test(record,(ROOT/record['path']).read_bytes())
        print('PASS source',len(m['files']))
    if a.downloads:
        for record in m['assets']:
            data=(a.downloads/record['path']).read_bytes()
            test(record,data)
        with zipfile.ZipFile(a.downloads/'GIMBAL-01-print.zip') as archive:
            if archive.testzip() or len(archive.namelist())!=len(m['print_archive']):
                raise ValueError('ZIP validation failed')
            for record in m['print_archive']:test(record,archive.read(record['path']))
        print('PASS downloads',len(m['assets']),'ZIP members',len(m['print_archive']))


if __name__=='__main__':main()
