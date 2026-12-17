"""Compare products.json exports from two catalogue runs."""
import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .snapshot import compare_snapshots, render_text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path, help='Earlier products.json')
    parser.add_argument('after', type=Path, help='Later products.json')
    parser.add_argument('-o', '--output', type=Path, help='Write JSON report to this file')
    parser.add_argument('--format', choices=('json', 'text'), default='json', help='Report format')
    parser.add_argument('--fail-on-change', action='store_true', help='Exit 1 when differences or unkeyed products need review')
    args = parser.parse_args()
    for path in (args.before, args.after):
        errors_path = path.parent / 'ingestion_errors.json'
        if path.name == 'products.json' and errors_path.is_file():
            errors = json.loads(errors_path.read_text(encoding='utf-8'))
            if not isinstance(errors, list) or errors:
                parser.error(f'Extraction errors in {errors_path}; comparison could misreport removals')
    before = json.loads(args.before.read_text(encoding='utf-8'))
    after = json.loads(args.after.read_text(encoding='utf-8'))
    result = compare_snapshots(before, after)
    report = (json.dumps(result, indent=2, ensure_ascii=False) + '\n'
              if args.format == 'json' else render_text(result))
    if args.output:
        if any(args.output.resolve() == path.resolve() or (args.output.exists() and path.exists() and args.output.samefile(path)) for path in (args.before, args.after)):
            parser.error('Output must differ from both inputs')
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=args.output.parent, delete=False) as stream:
            temporary = Path(stream.name)
            try:
                stream.write(report)
                stream.close()
                temporary.replace(args.output)
            finally:
                stream.close()
                temporary.unlink(missing_ok=True)
    else:
        print(report, end='')
    if args.fail_on_change and any(result[key] for key in ('added', 'removed', 'changed', 'unkeyed_before', 'unkeyed_after')):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
