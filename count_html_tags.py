#!/usr/bin/env python3
"""Count closing and self-closing HTML tags."""
import argparse
import html.parser
import sys


class HTMLTagCounter(html.parser.HTMLParser):
    def handle_endtag(self, tag):
        self.n_tags += 1

    def reset(self):
        super().reset()
        self.n_tags = 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='*', default=['-'],
                        help="HTML files (default: standard input)")
    parser.add_argument('-e', '--encoding', default='utf-8',
                        help='input file encoding (default: UTF-8)')
    args = parser.parse_args()
    results = []
    exitval = 0
    for filename in args.files:
        counter = HTMLTagCounter()
        try:
            if filename == '-':
                counter.feed(sys.stdin.read())
            else:
                with open(filename, encoding=args.encoding) as stream:
                    for chunk in iter(lambda: stream.read(65536), ''):
                        counter.feed(chunk)
            counter.close()
        except (OSError, UnicodeError, LookupError) as exc:
            print(f'{parser.prog}: {filename}: {exc}', file=sys.stderr)
            results.append((filename, 0))
            exitval = 1
        else:
            results.append((filename, counter.n_tags))

    width = max(len(str(count)) for _, count in results)
    for filename, count in results:
        if len(results) == 1:
            print(count)
        else:
            print(f'{count:{width}d} {filename}')
    return exitval


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
