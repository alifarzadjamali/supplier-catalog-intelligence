"""Compare products.json exports from two catalogue runs."""
import argparse
import json
from pathlib import Path

from .snapshot import compare_snapshots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path, help='Earlier products.json')
    parser.add_argument('after', type=Path, help='Later products.json')
    args = parser.parse_args()
    before = json.loads(args.before.read_text(encoding='utf-8'))
    after = json.loads(args.after.read_text(encoding='utf-8'))
    print(json.dumps(compare_snapshots(before, after), indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
