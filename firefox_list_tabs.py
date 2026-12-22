#!/usr/bin/env python3
"""List Firefox tabs from JSON or JSONLZ4 session recovery files."""

import argparse
import json
from pathlib import Path
import sys


def recovery_files():
    home = Path.home()
    roots = (home / '.mozilla/firefox', home / 'Library/Application Support/Firefox/Profiles')
    for root in roots:
        for profile in sorted(root.glob('*')):
            backup = profile / 'sessionstore-backups'
            candidates = (backup / 'recovery.jsonlz4', backup / 'recovery.js',
                          profile / 'sessionstore.jsonlz4', profile / 'sessionstore.js',
                          backup / 'recovery.baklz4', backup / 'recovery.bak',
                          backup / 'previous.jsonlz4', backup / 'previous.js')
            files = [candidate for candidate in candidates if candidate.is_file()]
            if files:
                yield files


def read_session(filename):
    data = filename.read_bytes()
    if data.startswith(b'mozLz40\0'):
        try:
            from lz4.block import decompress
        except ImportError as exc:
            raise ValueError('JSONLZ4 requires the Python lz4 package') from exc
        data = decompress(data[8:])
    return json.loads(data)


def tab_lines(session, template):
    windows = session['windows']
    if not isinstance(windows, list):
        raise ValueError('invalid Firefox windows list')
    for window in windows:
        for tab in window.get('tabs', []):
            entries = tab.get('entries', [])
            index = tab.get('index', len(entries)) - 1
            if 0 <= index < len(entries):
                entry = entries[index]
                url = entry.get('url', '')
                yield template % (entry.get('title') or url, url)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('template', nargs='?', default='%s (%s)',
                        help='printf-style format for title and URL')
    parser.add_argument('-f', '--file', type=Path, action='append',
                        help='session file (repeatable, defaults to Firefox profiles)')
    args = parser.parse_args()
    try:
        args.template % ('title', 'url')
    except (TypeError, ValueError) as exc:
        parser.error(f'invalid template: {exc}')
    groups = [[filename] for filename in args.file] if args.file else list(recovery_files())
    if not groups:
        print(f'{parser.prog}: no Firefox session files found', file=sys.stderr)
        return 1

    status = 0
    for files in groups:
        errors = []
        for filename in files:
            try:
                lines = list(tab_lines(read_session(filename), args.template))
            except (OSError, ValueError, TypeError, AttributeError, KeyError, RuntimeError) as exc:
                errors.append(f'{parser.prog}: {filename}: {exc}')
                continue
            for line in lines:
                print(line)
            break
        else:
            print(*errors, sep='\n', file=sys.stderr)
            status = 1
    return status


if __name__ == '__main__':
    sys.exit(main())
