#!/usr/bin/env python3
"""Find duplicate files by content."""
import argparse
import hashlib
import os
import stat
import sys
from shlex import quote


def listfiles(paths, recursive=False, onerror=None):
    """Enumerate regular files, without descending into nested directory symlinks."""
    files = {}

    def add(name):
        if stat.S_ISREG(os.stat(name).st_mode):
            files.setdefault(os.path.realpath(name), name)

    for name in paths:
        try:
            if os.path.isdir(name):
                if recursive:
                    for root, _, names in os.walk(name, onerror=onerror):
                        for file in names:
                            try:
                                add(os.path.join(root, file))
                            except OSError as exc:
                                if onerror:
                                    onerror(exc)
                else:
                    for file in os.listdir(name):
                        try:
                            add(os.path.join(name, file))
                        except OSError as exc:
                            if onerror:
                                onerror(exc)
            else:
                add(name)
        except OSError as exc:
            if onerror:
                onerror(exc)
    return sorted(files.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('-r', '--recursive', action='store_true',
                        help='operate recursively on directories')
    parser.add_argument('-v', '--verbose', action='store_true',
                        help='print the checksum of each file checked')
    parser.add_argument('files', nargs='+', help='files and directories to check')
    args = parser.parse_args()

    exitstatus = 0

    def report(exc):
        nonlocal exitstatus
        print(f'{parser.prog}: {exc}', file=sys.stderr)
        exitstatus = 1

    checksums = {}
    for file in listfiles(args.files, args.recursive, report):
        digest = hashlib.sha256()
        try:
            with open(file, 'rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(chunk)
        except OSError as exc:
            report(exc)
            continue
        checksum = digest.hexdigest()
        if args.verbose:
            print(f'{checksum}: {quote(file)}')
        checksums.setdefault(checksum, []).append(file)

    for checksum, files in sorted(checksums.items()):
        if len(files) > 1:
            print(f'-- {checksum} --')
            print(*map(quote, files), sep='\n')
    return exitstatus


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
