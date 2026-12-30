"""Command line: arabic-transliterator -s lpmq input.txt -o output.txt"""
import argparse
import sys

from arabic_transliterator import __version__, list_systems, transliterate


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog='arabic-transliterator', description='Transliterate vocalised Arabic text to Latin script.')
    p.add_argument('input', nargs='?', help='UTF-8 text file (default: standard input)')
    p.add_argument('-s', '--system', choices=list(list_systems()), help='transliteration system')
    p.add_argument('-o', '--output', help='output file (default: standard output)')
    p.add_argument('--list', action='store_true', help='list the available systems')
    p.add_argument('--version', action='version', version=__version__)
    a = p.parse_args(argv)
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    if a.list:
        for sid, name in list_systems().items():
            print(f'{sid:12}{name}')
        return 0
    if not a.system:
        p.error('choose a system with -s (see --list)')
    if a.input:
        try:
            with open(a.input, encoding='utf-8-sig') as f:
                text = f.read()
        except (OSError, UnicodeDecodeError) as e:
            p.error(f'cannot read {a.input}: {e}')
    else:
        text = sys.stdin.read()
    result = transliterate(text, a.system)
    if a.output:
        with open(a.output, 'w', encoding='utf-8') as f:
            f.write(result)
    else:
        sys.stdout.write(result if result.endswith('\n') else result + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
