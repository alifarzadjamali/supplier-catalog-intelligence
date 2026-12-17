"""Compare products.json exports from two catalogue runs."""
import argparse
import json
from pathlib import Path

from .snapshot import compare_snapshots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path, help='Earlier products.json')
    parser.add_argument('after', type=Path, help='Later products.json')
    parser.add_argument('-o', '--output', type=Path, help='Write JSON report to this file')
    args = parser.parse_args()
    before = json.loads(args.before.read_text(encoding='utf-8'))
    after = json.loads(args.after.read_text(encoding='utf-8'))
    report = json.dumps(compare_snapshots(before, after), indent=2, ensure_ascii=False) + '\n'
    if args.output:
        if any(args.output.resolve() == path.resolve() or (args.output.exists() and path.exists() and args.output.samefile(path)) for path in (args.before, args.after)):
            parser.error('Output must differ from both inputs')
        args.output.write_text(report, encoding='utf-8')
    else:
        print(report, end='')


if __name__ == '__main__':
    main()
