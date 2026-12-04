"""Create a correction file for explicit application on the next run."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from .review import apply_corrections
from .core import FIELDS


def pending_corrections(products, corrections):
    if not isinstance(corrections, list) or any(not isinstance(item, dict) for item in corrections):
        raise ValueError("Corrections must be a list of records")
    by_product = defaultdict(list)
    for item in corrections:
        product_id = item.get("product_id")
        if isinstance(product_id, str):
            by_product[product_id].append(item)
    offsets = {}
    pending = []
    for product in products:
        audit = product.get("audit", [])
        product_id = product["id"]
        entries = by_product.get(product_id, [])
        if entries[:len(audit)] != audit:
            raise ValueError(f"Correction file does not contain the applied history for {product_id}")
        offsets[product_id] = len(audit)
    for item in corrections:
        product_id = item.get("product_id")
        if isinstance(product_id, str) and offsets.get(product_id, 0):
            offsets[product_id] -= 1
        else:
            pending.append(item)
    return pending


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('products',type=Path,help='products.json from an extraction run')
    parser.add_argument('--id',required=True,help='Product ID from review_queue.csv')
    parser.add_argument('--field',required=True,choices=FIELDS)
    parser.add_argument('--value',required=True)
    parser.add_argument('--reviewer',required=True)
    parser.add_argument('--reason',required=True)
    parser.add_argument('-o','--output',type=Path,required=True,help='Correction JSON (existing entries preserved)')
    args=parser.parse_args()
    output = args.output.resolve()
    if output == args.products.resolve() or (output.exists() and output.samefile(args.products)):
        parser.error('Correction output must differ from source products')
    products=json.loads(args.products.read_text(encoding='utf-8'))
    corrections=json.loads(args.output.read_text(encoding='utf-8')) if args.output.exists() else []
    current=apply_corrections(products,pending_corrections(products,corrections))
    product=next((p for p in current if p['id']==args.id),None)
    if product is None:
        parser.error('Unknown product ID')
    correction=dict(product_id=args.id,field=args.field,old=product['raw'][args.field],new=args.value,
                    reviewer=args.reviewer,reason=args.reason,timestamp=datetime.now(timezone.utc).isoformat())
    apply_corrections(current,[correction])
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(json.dumps(corrections + [correction], indent=2))
            stream.close()
            temporary.replace(output)
        finally:
            stream.close()
            temporary.unlink(missing_ok=True)
    print(f'Correction saved to {args.output}; apply with catalog-intel --corrections')


if __name__=='__main__':
    main()
